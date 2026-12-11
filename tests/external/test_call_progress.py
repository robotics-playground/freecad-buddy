"""Progress notifications, cancel-while-queued and async dispatch at the queue owner (AD-27)."""

from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
from types import SimpleNamespace
from unittest import mock

import anyio
import pytest
import uvicorn
from mcp import types
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.memory import create_connected_server_and_client_session
from mcp.shared.session import RequestResponder

from freecad_buddy.adapters import call_progress
from freecad_buddy.adapters.audit_log import AuditSink
from freecad_buddy.adapters.call_progress import ProgressTarget, dispatch_with_progress
from freecad_buddy.adapters.mcp_server import Capabilities, build_server
from freecad_buddy.adapters.rpc_client import bridge_busy_envelope
from freecad_buddy.hosts.gui_external.entry import build_app, build_proxy_server
from freecad_buddy.hosts.rpc_proxy import build_proxy_registry
from freecad_buddy.usecases.operator_settings import SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE

INTERVAL_S = 0.05
SHIPPED_INTERVAL_S = call_progress.PROGRESS_INTERVAL_S


def _ok() -> dict:
    return {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": {},
        "text": "",
    }


class _GatedClient:
    """A listener client that holds each call open while ``gate`` is cleared."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self.gate = threading.Event()
        self.gate.set()
        self.entered = threading.Event()
        self.active = 0
        self.max_active = 0
        self._lock = threading.Lock()

    def call(self, method, params=None, *, read_timeout_s=None):
        with self._lock:
            self.calls.append((method, dict(params or {})))
            self.active += 1
            self.max_active = max(self.max_active, self.active)
        self.entered.set()
        try:
            self.gate.wait(10)
            return _ok()
        finally:
            with self._lock:
                self.active -= 1


class _FakeSession:
    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[dict] = []
        self.fail = fail
        self.attempts = 0

    async def send_progress_notification(
        self, progress_token, progress, total=None, message=None, related_request_id=None
    ) -> None:
        self.attempts += 1
        if self.fail:
            raise RuntimeError("stream closed")
        self.sent.append(
            {
                "token": progress_token,
                "progress": progress,
                "message": message,
                "request_id": related_request_id,
            }
        )


class _SlowRegistry:
    def __init__(self, seconds: float) -> None:
        self.seconds = seconds

    def dispatch(self, name, args):
        call_progress.current_progress.get().mark_running()
        time.sleep(self.seconds)
        return _ok()


@pytest.fixture(autouse=True)
def _fast_ticks(monkeypatch):
    monkeypatch.setattr(call_progress, "PROGRESS_INTERVAL_S", INTERVAL_S)
    monkeypatch.delenv(SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE, raising=False)


def _registry(client, *, margin=5.0, queue_limit=60.0):
    return build_proxy_registry(
        client, Capabilities(script_exec=True), read_margin_s=margin, queue_limit_s=queue_limit
    )


def _target(session) -> ProgressTarget:
    return ProgressTarget(session=session, request_id=7, token="tok")


def test_Should_send_running_ticks_with_rising_elapsed_When_a_call_runs_with_a_token():
    # Arrange
    session = _FakeSession()
    registry = _SlowRegistry(0.35)

    # Act
    envelope = asyncio.run(
        dispatch_with_progress(registry, "query_object", {}, target=_target(session))
    )

    # Assert
    assert envelope["status"] == "OK"
    assert len(session.sent) >= 2
    assert all(tick["token"] == "tok" and tick["request_id"] == 7 for tick in session.sent)
    assert all(tick["message"].startswith("running, ") for tick in session.sent)
    elapsed = [tick["progress"] for tick in session.sent]
    assert elapsed == sorted(elapsed) and len(set(elapsed)) == len(elapsed)


def test_Should_send_queued_ticks_then_running_When_a_call_waits_behind_another():
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client)
    session = _FakeSession()

    async def scenario():
        async with anyio.create_task_group() as group:
            group.start_soon(dispatch_with_progress, registry, "query_object", {"doc": "d"}, None)
            await anyio.to_thread.run_sync(client.entered.wait, 5)
            second = {}

            async def run_second():
                second["envelope"] = await dispatch_with_progress(
                    registry, "query_object", {"doc": "e"}, target=_target(session)
                )

            group.start_soon(run_second)
            await anyio.sleep(0.3)
            client.gate.set()
        return second["envelope"]

    # Act
    envelope = asyncio.run(scenario())

    # Assert
    assert envelope["status"] == "OK"
    messages = [tick["message"] for tick in session.sent]
    assert messages and messages[0].startswith("queued, ")
    assert "s elapsed" in messages[0]


def test_Should_send_nothing_When_the_request_has_no_progress_token():
    # Arrange
    registry = _SlowRegistry(0.3)

    # Act
    envelope = asyncio.run(dispatch_with_progress(registry, "query_object", {}, target=None))

    # Assert
    assert envelope["status"] == "OK"


def test_Should_stop_ticking_When_the_call_completes():
    # Arrange
    session = _FakeSession()
    registry = _SlowRegistry(0.2)

    async def scenario():
        with anyio.fail_after(3):
            await dispatch_with_progress(registry, "query_object", {}, target=_target(session))
        count = len(session.sent)
        await anyio.sleep(0.3)
        return count

    # Act
    count_at_completion = asyncio.run(scenario())

    # Assert
    assert len(session.sent) == count_at_completion


def test_Should_tick_every_five_seconds_When_the_interval_is_not_overridden():
    # Arrange
    expected_interval_s = 5.0

    # Act
    shipped_interval_s = SHIPPED_INTERVAL_S

    # Assert
    assert shipped_interval_s == expected_interval_s


class _Meta:
    def __init__(self, token) -> None:
        self.progressToken = token


class _FakeServer:
    def __init__(self, meta) -> None:
        self.request_context = SimpleNamespace(meta=meta, session="s", request_id=3)


@pytest.mark.parametrize("meta", [None, _Meta(None)])
def test_Should_return_no_target_When_the_request_carries_no_progress_token(meta):
    # Arrange
    server = _FakeServer(meta)

    # Act
    target = call_progress.progress_target(server)

    # Assert
    assert target is None


def test_Should_return_the_token_as_sent_When_the_request_carries_token_zero():
    # Arrange
    server = _FakeServer(_Meta(0))

    # Act
    target = call_progress.progress_target(server)

    # Assert
    assert target is not None and target.token == 0


def test_Should_complete_the_call_When_a_progress_send_fails():
    # Arrange
    session = _FakeSession(fail=True)
    registry = _SlowRegistry(0.4)

    # Act
    envelope = asyncio.run(
        dispatch_with_progress(registry, "query_object", {}, target=_target(session))
    )

    # Assert
    assert envelope["status"] == "OK"
    assert session.attempts == 1


def test_Should_not_send_When_the_cancel_lands_while_the_waiter_holds_the_turn():
    # Arrange
    from freecad_buddy.adapters.call_progress import CallProgress, current_progress
    from freecad_buddy.hosts.rpc_proxy import CallQueue

    queue = CallQueue(5.0)
    sent: list[int] = []
    progress = CallProgress()
    context_token = current_progress.set(progress)
    progress.cancelled.set()

    # Act
    try:
        envelope = queue.run(lambda: sent.append(1) or _ok())
    finally:
        current_progress.reset(context_token)

    # Assert
    assert sent == []
    assert envelope["detail"]["code"] == "bridge.busy"
    assert "cancelled" in envelope["detail"]["message"]


def test_Should_not_send_When_the_cancel_lands_between_the_turn_and_the_send(monkeypatch):
    # Arrange
    from freecad_buddy.adapters.call_progress import CallProgress, current_progress
    from freecad_buddy.hosts.rpc_proxy import CallQueue

    queue = CallQueue(5.0)
    sent: list[int] = []
    progress = CallProgress()

    def acquire_then_cancel(self, waiting_progress):
        self._lock.acquire()
        waiting_progress.cancelled.set()
        return True

    monkeypatch.setattr(CallQueue, "_wait_for_turn", acquire_then_cancel)
    context_token = current_progress.set(progress)

    # Act
    try:
        envelope = queue.run(lambda: sent.append(1) or _ok())
    finally:
        current_progress.reset(context_token)

    # Assert
    assert sent == []
    assert envelope["detail"]["code"] == "bridge.busy"
    assert "cancelled" in envelope["detail"]["message"]


def test_Should_never_send_a_queued_call_to_FreeCAD_When_the_client_cancels_it():
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client)

    async def scenario():
        async with anyio.create_task_group() as group:
            group.start_soon(dispatch_with_progress, registry, "query_object", {"doc": "A"}, None)
            await anyio.to_thread.run_sync(client.entered.wait, 5)
            with anyio.move_on_after(0.2):
                await dispatch_with_progress(registry, "query_object", {"doc": "B"}, target=None)
            await anyio.sleep(0.3)
            client.gate.set()
            await anyio.sleep(0.4)

    # Act
    asyncio.run(scenario())

    # Assert
    assert [params["doc"] for _method, params in client.calls] == ["A"]


def test_Should_finish_the_sent_call_before_the_cancel_surfaces_When_a_running_call_is_cancelled():
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client)

    async def scenario():
        async def release_later():
            await anyio.sleep(0.4)
            client.gate.set()

        async with anyio.create_task_group() as group:
            group.start_soon(release_later)
            started = time.monotonic()
            with anyio.move_on_after(0.2):
                await dispatch_with_progress(registry, "query_object", {"doc": "A"}, target=None)
            cancelled_after_s = time.monotonic() - started
        second = await dispatch_with_progress(registry, "query_object", {"doc": "B"}, target=None)
        return cancelled_after_s, second

    # Act
    cancelled_after_s, second = asyncio.run(scenario())

    # Assert
    assert cancelled_after_s >= 0.35
    assert second["status"] == "OK"
    assert [params["doc"] for _method, params in client.calls] == ["A", "B"]
    assert client.max_active == 1


def test_Should_answer_without_sending_When_the_before_send_check_refuses():
    # Arrange
    client = _GatedClient()
    registry = _registry(client)
    refusal = bridge_busy_envelope("refused at the turn")

    # Act
    envelope = asyncio.run(
        dispatch_with_progress(
            registry, "query_object", {"doc": "A"}, None, before_send=lambda: refusal
        )
    )

    # Assert
    assert envelope is refusal
    assert client.calls == []


def test_Should_refuse_the_queued_mutation_as_suspect_When_the_call_before_it_timed_out():
    # Arrange
    timed_out = {
        "schema": "fcb.result-envelope/1",
        "status": "TIMEOUT",
        "detail": {"code": "TIMEOUT", "message": "late", "data": {"marshal_timeout": True}},
        "structured_content": {},
        "text": "",
    }

    class _TimingOutClient(_GatedClient):
        def call(self, method, params=None, *, read_timeout_s=None):
            super().call(method, params, read_timeout_s=read_timeout_s)
            return timed_out

    client = _TimingOutClient()
    client.gate.clear()
    registry = _registry(client, margin=0.0)
    server = build_server(registry, Capabilities(script_exec=True), AuditSink(_null_audit()))
    handler = server.request_handlers[types.CallToolRequest]

    def request(code):
        return types.CallToolRequest(
            method="tools/call",
            params=types.CallToolRequestParams(
                name="script_exec", arguments={"doc": "A", "code": code}
            ),
        )

    async def scenario():
        first = asyncio.ensure_future(handler(request("first")))
        await anyio.to_thread.run_sync(client.entered.wait, 5)
        second = asyncio.ensure_future(handler(request("second")))
        await anyio.sleep(0.3)
        client.gate.set()
        await first
        return (await second).root

    # Act
    refused = asyncio.run(scenario())

    # Assert
    assert refused.structuredContent["status"] == "INVALID_INPUT"
    assert "document-suspect" in refused.structuredContent["detail"]["message"]
    assert [params["code"] for _method, params in client.calls] == ["first"]


def _serve_headless(registry, tmp_path):
    return build_server(registry, Capabilities(script_exec=True), AuditSink(tmp_path / "a.jsonl"))


def _serve_gui(registry, _tmp_path):
    return build_proxy_server(registry, Capabilities(script_exec=True))


@pytest.mark.parametrize("serve", [_serve_headless, _serve_gui])
@pytest.mark.parametrize("cancel_while", ["running", "queued"])
def test_Should_keep_the_session_alive_When_a_client_cancels_a_call(tmp_path, serve, cancel_while):
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client, margin=0.0)
    server = serve(registry, tmp_path)
    from mcp.shared.exceptions import McpError

    async def scenario():
        async with create_connected_server_and_client_session(server) as session:
            holder = None
            if cancel_while == "queued":
                holder = asyncio.ensure_future(
                    session.call_tool("script_exec", {"doc": "H", "code": "pass"})
                )
                await anyio.to_thread.run_sync(client.entered.wait, 5)
            call = asyncio.ensure_future(
                session.call_tool("script_exec", {"doc": "A", "code": "pass"})
            )
            await anyio.sleep(0.3)
            request_id = 2 if cancel_while == "queued" else 1
            await session.send_notification(
                types.ClientNotification(
                    types.CancelledNotification(
                        method="notifications/cancelled",
                        params=types.CancelledNotificationParams(requestId=request_id),
                    )
                )
            )
            await anyio.sleep(0.3)
            client.gate.set()
            with pytest.raises(McpError):
                await call
            if holder is not None:
                await holder
            return await session.list_tools()

    # Act
    listed = asyncio.run(asyncio.wait_for(scenario(), 20))

    # Assert
    assert listed.tools


def test_Should_write_the_audit_pair_When_a_running_headless_call_is_cancelled(tmp_path):
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client, margin=0.0)
    audit_path = tmp_path / "audit.jsonl"
    server = build_server(registry, Capabilities(script_exec=True), AuditSink(audit_path))
    handler = server.request_handlers[types.CallToolRequest]
    request = types.CallToolRequest(
        method="tools/call",
        params=types.CallToolRequestParams(
            name="script_exec", arguments={"doc": "A", "code": "pass"}
        ),
    )

    async def scenario():
        async def release_later():
            await anyio.sleep(0.4)
            client.gate.set()

        async with anyio.create_task_group() as group:
            group.start_soon(release_later)
            with anyio.move_on_after(0.2):
                await handler(request)

    # Act
    asyncio.run(scenario())

    # Assert
    records = [json.loads(line) for line in audit_path.read_text(encoding="utf-8").splitlines()]
    assert len(records) == 2
    assert [call_params["doc"] for _method, call_params in client.calls] == ["A"]
    assert records[1]["verify_verdict"] == "OK"


def test_Should_name_a_hung_FreeCAD_When_three_handshake_refusals_come_in_a_row():
    # Arrange
    class _HungClient:
        def __init__(self) -> None:
            self.answers = [bridge_busy_envelope("handshake timed out")] * 3 + [_ok()]
            self.answers += [bridge_busy_envelope("handshake timed out")]

        def call(self, method, params=None, *, read_timeout_s=None):
            return dict(self.answers.pop(0))

    registry = _registry(_HungClient())

    # Act
    envelopes = [registry.dispatch("query_object", {"doc": "d", "name": "A"}) for _ in range(5)]
    messages = [(envelope.get("detail") or {}).get("message", "") for envelope in envelopes]

    # Assert
    assert "hung" not in messages[0] and "hung" not in messages[1]
    assert "FreeCAD may be hung" in messages[2] and "restart" in messages[2]
    assert "hung" not in messages[4]


def test_Should_refuse_the_second_call_with_bridge_busy_When_the_headless_front_dispatches_async():
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client, margin=0.0, queue_limit=0.3)
    server = build_server(registry, Capabilities(script_exec=True), AuditSink(_null_audit()))
    handler = server.request_handlers[types.CallToolRequest]

    def request(name, arguments):
        return types.CallToolRequest(
            method="tools/call",
            params=types.CallToolRequestParams(name=name, arguments=arguments),
        )

    async def scenario():
        first = asyncio.ensure_future(handler(request("script_exec", {"doc": "A", "code": "pass"})))
        await anyio.to_thread.run_sync(client.entered.wait, 5)
        second = await handler(request("script_exec", {"doc": "B", "code": "pass"}))
        client.gate.set()
        await first
        return second.root

    # Act
    refused = asyncio.run(scenario())

    # Assert
    assert refused.structuredContent["detail"]["code"] == "bridge.busy"
    assert refused.structuredContent["detail"]["data"]["started"] is False


def _null_audit():
    import tempfile
    from pathlib import Path

    return Path(tempfile.mkdtemp()) / "audit.jsonl"


def test_Should_relay_progress_to_a_client_When_the_proxy_serves_a_call_with_a_token():
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client)
    server = build_proxy_server(registry, Capabilities(script_exec=True))
    received: list[tuple[float, str | None]] = []

    async def on_progress(progress, total, message):
        received.append((progress, message))
        client.gate.set()

    async def scenario():
        async with create_connected_server_and_client_session(server) as session:
            return await session.call_tool(
                "query_tree_summary",
                {"doc": "d"},
                progress_callback=on_progress,
            )

    # Act
    result = asyncio.run(scenario())

    # Assert
    assert result.isError is False
    assert received
    assert received[0][1].split(",")[0] in {"queued", "running"}


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def test_Should_deliver_progress_over_streamable_http_When_a_raw_client_sends_a_token():
    # Arrange
    client = _GatedClient()
    client.gate.clear()
    registry = _registry(client)
    server = build_proxy_server(registry, Capabilities(script_exec=True))
    app = build_app(server, client)  # type: ignore[arg-type]
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=None)
    http_server = uvicorn.Server(config)
    thread = threading.Thread(target=http_server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not http_server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    received: list[tuple[float, str | None]] = []

    async def on_progress(progress, total, message):
        received.append((progress, message))
        client.gate.set()

    async def scenario():
        async with streamable_http_client(f"http://127.0.0.1:{port}/mcp") as streams:
            read, write = streams[0], streams[1]
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await session.call_tool(
                    "query_tree_summary", {"doc": "d"}, progress_callback=on_progress
                )

    # Act
    try:
        result = asyncio.run(asyncio.wait_for(scenario(), 30))
    finally:
        http_server.should_exit = True
        thread.join(5)

    # Assert
    assert result.isError is False
    assert received
    assert received[0][1].startswith("running, ")


class _CountingClient:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def call(self, method, params=None, *, read_timeout_s=None):
        self.calls.append(method)
        return _ok()


_SCRIPT_EXEC_CALL = ("script_exec", {"doc": "A", "code": "1"})
_NON_EXEC_MUTATION_CALL = ("document_object_delete", {"doc": "A", "objects": ["Box"]})


def _cancel_after_loop_turns(front: str, turns: int, tmp_path, call_spec=_SCRIPT_EXEC_CALL):
    """Cancel a call ``turns`` loop turns after it was sent, over a real SDK session.

    Returns the sent count, the audit line count, the session state, the verdict of the last
    audit record (``None`` when there is no record) and where the server saw the cancel:
    ``"before_answer"`` while the handler ran or before it started, ``"after_answer"`` once the
    handler had returned, or ``None`` when the request was already finished.
    """
    tool, arguments = call_spec
    client = _CountingClient()
    audit_path = tmp_path / f"audit-{front}-{turns}.jsonl"
    registry = _registry(client, margin=0.0)
    if front == "headless":
        server = build_server(registry, Capabilities(script_exec=True), AuditSink(audit_path))
    else:
        server = build_proxy_server(registry, Capabilities(script_exec=True))
    outcome = {"session": "alive", "handler_returned": False, "cancel_landed": None}
    call_handler = server.request_handlers[types.CallToolRequest]
    sdk_cancel = RequestResponder.cancel

    async def recording_handler(request):
        result = await call_handler(request)
        outcome["handler_returned"] = True
        return result

    async def recording_cancel(responder):
        landed = "after_answer" if outcome["handler_returned"] else "before_answer"
        outcome["cancel_landed"] = landed
        await sdk_cancel(responder)

    server.request_handlers[types.CallToolRequest] = recording_handler

    async def scenario():
        async with create_connected_server_and_client_session(server) as session:
            await session.list_tools()
            call = asyncio.ensure_future(session.call_tool(tool, arguments))
            for _ in range(turns):
                await asyncio.sleep(0)
            await session.send_notification(
                types.ClientNotification(
                    types.CancelledNotification(
                        method="notifications/cancelled",
                        params=types.CancelledNotificationParams(requestId=2),
                    )
                )
            )
            try:
                await asyncio.wait_for(call, 3)
            except Exception:  # noqa: BLE001 - the cancel and the answer are both fine here
                pass
            try:
                await asyncio.wait_for(session.list_tools(), 3)
            except Exception:  # noqa: BLE001
                outcome["session"] = "dead"

    try:
        with mock.patch.object(RequestResponder, "cancel", recording_cancel):
            asyncio.run(asyncio.wait_for(scenario(), 15))
    except BaseException:  # noqa: BLE001
        outcome["session"] = "dead"
    audit_lines = audit_path.read_text(encoding="utf-8").splitlines() if audit_path.exists() else []
    last_verdict = json.loads(audit_lines[-1]).get("verify_verdict") if audit_lines else None
    return (
        len(client.calls),
        len(audit_lines),
        outcome["session"],
        last_verdict,
        outcome["cancel_landed"],
    )


@pytest.mark.parametrize("call_spec", [_SCRIPT_EXEC_CALL, _NON_EXEC_MUTATION_CALL])
def test_Should_keep_the_audit_pair_of_a_sent_call_When_the_cancel_lands_at_any_loop_turn(
    tmp_path, call_spec
):
    # Arrange
    turns_to_try = range(30)

    # Act
    results = {
        turn: _cancel_after_loop_turns("headless", turn, tmp_path, call_spec)
        for turn in turns_to_try
    }

    # Assert
    sent_without_pair = [
        t for t, (sent, lines, _, _, _) in results.items() if sent == 1 and lines != 2
    ]
    unpaired_before = [
        t for t, (sent, lines, _, _, _) in results.items() if sent == 0 and lines not in (0, 2)
    ]
    sent_without_answer_verdict = [
        t for t, (sent, _, _, verdict, _) in results.items() if sent == 1 and verdict != "OK"
    ]
    assert sent_without_pair == []
    assert unpaired_before == []
    assert sent_without_answer_verdict == []


def test_Should_keep_the_gui_session_When_the_cancel_lands_before_the_handler_answers(tmp_path):
    """The SDK's own window stays out: a cancel that lands while ``respond()`` writes the answer.

    ``RequestResponder.cancel`` does not check ``_completed``, so that cancel stops the write and
    the ``CancelledError`` escapes ``_handle_request``: the session ends. The loop turn of that
    window moves with the worker thread's wall-clock finish, so a count of dead turns is not stable.
    """
    # Arrange
    turns_to_try = range(30)

    # Act
    results = {turn: _cancel_after_loop_turns("gui", turn, tmp_path) for turn in turns_to_try}

    # Assert
    dead_before_answer = [
        turn
        for turn, (_, _, session, _, landed) in results.items()
        if session == "dead" and landed != "after_answer"
    ]
    cancelled_while_sent = [
        turn
        for turn, (sent, _, _, _, landed) in results.items()
        if sent == 1 and landed == "before_answer"
    ]
    assert all(sent <= 1 for sent, _, _, _, _ in results.values())
    assert dead_before_answer == []
    assert cancelled_while_sent != []
