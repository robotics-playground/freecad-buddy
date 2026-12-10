"""Proxy call queue, bridge.busy refusal and per-call run budgets (AD-27, AD-4)."""

from __future__ import annotations

import threading
import time

import pytest

from freecad_buddy.adapters.mcp_server import Capabilities
from freecad_buddy.hosts.rpc_proxy import build_proxy_registry
from freecad_buddy.usecases.operator_settings import SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE

GUI_MARGIN_S = 5.0


def _ok() -> dict:
    return {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": {},
        "text": "",
    }


class _RecordingClient:
    """Records each call and its read timeout; holds a call open while ``gate`` is cleared."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict, float | None]] = []
        self.gate = threading.Event()
        self.gate.set()
        self.entered = threading.Event()

    def call(self, method, params=None, *, read_timeout_s=None):
        self.calls.append((method, dict(params or {}), read_timeout_s))
        self.entered.set()
        self.gate.wait(10)
        return _ok()


@pytest.fixture(autouse=True)
def _no_operator_cap(monkeypatch):
    monkeypatch.delenv(SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE, raising=False)


def _registry(client, *, margin=GUI_MARGIN_S, queue_limit=60.0, exec_on=True):
    return build_proxy_registry(
        client,
        Capabilities(script_exec=exec_on),
        read_margin_s=margin,
        queue_limit_s=queue_limit,
    )


def _in_thread(fn):
    box: dict = {}
    thread = threading.Thread(target=lambda: box.update(result=fn()), daemon=True)
    thread.start()
    return thread, box


def test_Should_refuse_with_bridge_busy_When_a_call_waits_the_queue_limit():
    # Arrange
    client = _RecordingClient()
    client.gate.clear()
    target = _registry(client, queue_limit=0.2)
    running, _ = _in_thread(lambda: target.dispatch("query_object", {"doc": "d", "name": "A"}))
    assert client.entered.wait(5)

    # Act
    refused = target.dispatch("query_object", {"doc": "d", "name": "B"})

    # Assert
    client.gate.set()
    running.join(5)
    assert refused["status"] == "TIMEOUT"
    assert refused["detail"]["code"] == "bridge.busy"
    assert refused["detail"]["data"]["started"] is False
    assert [params["name"] for _method, params, _timeout in client.calls] == ["A"]


def test_Should_apply_a_refused_call_once_When_the_caller_sends_it_again():
    # Arrange
    client = _RecordingClient()
    client.gate.clear()
    target = _registry(client, queue_limit=0.2)
    running, _ = _in_thread(lambda: target.dispatch("query_object", {"doc": "d", "name": "A"}))
    assert client.entered.wait(5)
    refused = target.dispatch("query_object", {"doc": "d", "name": "B"})
    client.gate.set()
    running.join(5)

    # Act
    resent = target.dispatch("query_object", {"doc": "d", "name": "B"})

    # Assert
    assert refused["detail"]["code"] == "bridge.busy"
    assert resent["status"] == "OK"
    assert [params["name"] for _method, params, _timeout in client.calls] == ["A", "B"]


def test_Should_serve_a_queued_call_When_the_running_call_ends_inside_the_queue_limit():
    # Arrange
    client = _RecordingClient()
    client.gate.clear()
    target = _registry(client, queue_limit=5.0)
    running, _ = _in_thread(lambda: target.dispatch("query_object", {"doc": "d", "name": "A"}))
    assert client.entered.wait(5)
    waiting, box = _in_thread(lambda: target.dispatch("query_object", {"doc": "d", "name": "B"}))

    # Act
    client.gate.set()
    running.join(5)
    waiting.join(5)

    # Assert
    assert box["result"]["status"] == "OK"
    assert len(client.calls) == 2


@pytest.mark.parametrize(("margin", "expected_s"), [(5.0, 35.0), (0.0, 30.0)])
def test_Should_read_for_the_catalog_budget_plus_the_margin_When_a_typed_tool_is_called(
    margin, expected_s
):
    # Arrange
    client = _RecordingClient()
    target = _registry(client, margin=margin)

    # Act
    target.dispatch("query_object", {"doc": "d", "name": "A"})

    # Assert
    assert client.calls[0][2] == expected_s


@pytest.mark.parametrize(
    ("margin", "params", "expected_s"),
    [
        (5.0, {"timeout_s": 300}, 305.0),
        (0.0, {"timeout_s": 300}, 300.0),
        (5.0, {}, 125.0),
        (0.0, {}, 120.0),
    ],
)
def test_Should_read_for_the_script_budget_plus_the_margin_When_script_exec_is_called(
    margin, params, expected_s
):
    # Arrange
    client = _RecordingClient()
    target = _registry(client, margin=margin)

    # Act
    result = target.dispatch("script_exec", {"doc": "d", "code": "pass", **params})

    # Assert
    assert result["status"] == "OK"
    assert client.calls[0][1].get("timeout_s") == params.get("timeout_s")
    assert client.calls[0][2] == expected_s


@pytest.mark.parametrize("timeout_s", [601, 0, -5, 10**400, True, "9"])
def test_Should_refuse_with_invalid_input_When_the_script_budget_is_over_the_cap_or_not_positive(
    timeout_s,
):
    # Arrange
    client = _RecordingClient()
    target = _registry(client)

    # Act
    result = target.dispatch("script_exec", {"doc": "d", "code": "pass", "timeout_s": timeout_s})

    # Assert
    assert result["status"] == "INVALID_INPUT"
    assert client.calls == []


def test_Should_use_the_operator_cap_When_the_environment_sets_it(monkeypatch):
    # Arrange
    monkeypatch.setenv(SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE, "100")
    client = _RecordingClient()
    target = _registry(client)

    # Act
    over = target.dispatch("script_exec", {"doc": "d", "code": "pass", "timeout_s": 101})
    within = target.dispatch("script_exec", {"doc": "d", "code": "pass", "timeout_s": 100})

    # Assert
    assert over["status"] == "INVALID_INPUT"
    assert within["status"] == "OK"
    assert client.calls[0][2] == 105.0


def test_Should_give_a_mesh_self_read_the_verify_tool_budget_When_a_mesh_verifier_is_called():
    # Arrange
    client = _RecordingClient()
    target = _registry(client)
    verify_budget_s = target.get("verify_export_stl").timeout_s

    # Act
    target.dispatch("verify_export_stl", {"export_id": "e1"})

    # Assert
    assert client.calls[0][0] == "export_self_read_stl"
    assert client.calls[0][2] == verify_budget_s + GUI_MARGIN_S


def test_Should_cap_the_default_budget_When_the_operator_cap_is_below_120(monkeypatch):
    # Arrange
    monkeypatch.setenv(SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE, "60")
    client = _RecordingClient()
    target = _registry(client, margin=0.0)

    # Act
    target.dispatch("script_exec", {"doc": "d", "code": "pass"})

    # Assert
    assert client.calls[0][2] == 60.0


def test_Should_refuse_an_invalid_budget_at_once_When_the_queue_is_held():
    # Arrange
    client = _RecordingClient()
    client.gate.clear()
    target = _registry(client, queue_limit=30.0)
    running, _ = _in_thread(lambda: target.dispatch("query_object", {"doc": "d", "name": "A"}))
    assert client.entered.wait(5)
    started = time.monotonic()

    # Act
    result = target.dispatch("script_exec", {"doc": "d", "code": "pass", "timeout_s": 0})

    # Assert
    elapsed_s = time.monotonic() - started
    client.gate.set()
    running.join(5)
    assert result["status"] == "INVALID_INPUT"
    assert elapsed_s < 2.0


def test_Should_not_mark_the_document_suspect_When_a_mutating_call_is_refused_as_busy(tmp_path):
    # Arrange
    import asyncio

    from mcp import types

    from freecad_buddy.adapters.audit_log import AuditSink
    from freecad_buddy.adapters.mcp_server import build_server

    client = _RecordingClient()
    client.gate.clear()
    caps = Capabilities(script_exec=True)
    registry = _registry(client, queue_limit=0.2)
    server = build_server(registry, caps, AuditSink(tmp_path / "audit.jsonl"))
    handler = server.request_handlers[types.CallToolRequest]

    def call(name, arguments):
        request = types.CallToolRequest(
            method="tools/call",
            params=types.CallToolRequestParams(name=name, arguments=arguments),
        )
        return asyncio.run(handler(request)).root

    running, _ = _in_thread(lambda: call("script_exec", {"doc": "d", "code": "pass"}))
    assert client.entered.wait(5)
    refused = call("script_exec", {"doc": "d", "code": "again"})
    client.gate.set()
    running.join(5)

    # Act
    resent = call("script_exec", {"doc": "d", "code": "again"})

    # Assert
    assert refused.structuredContent["detail"]["code"] == "bridge.busy"
    assert resent.structuredContent["status"] == "OK"
    assert [params["code"] for _method, params, _timeout in client.calls] == ["pass", "again"]


def test_Should_not_name_a_hung_freecad_When_the_earlier_call_is_within_twice_its_budget():
    # Arrange
    from freecad_buddy.adapters.rpc_dispatch import busy_envelope

    class _BusyClient:
        def call(self, method, params=None, *, read_timeout_s=None):
            return busy_envelope(running_s=150.0, budget_s=120.0)

    target = _registry(_BusyClient())

    # Act
    replies = [target.dispatch("query_object", {"doc": "d", "name": "A"}) for _ in range(4)]

    # Assert
    assert [reply["detail"]["code"] for reply in replies] == ["bridge.busy"] * 4
    assert all(reply["detail"]["data"]["started"] is False for reply in replies)
    assert all("hung" not in reply["detail"]["message"] for reply in replies)
    assert "still running in FreeCAD" in replies[3]["detail"]["message"]


def test_Should_name_a_hung_freecad_When_the_earlier_call_has_run_past_twice_its_budget():
    # Arrange
    from freecad_buddy.adapters.rpc_dispatch import busy_envelope

    class _BusyClient:
        def call(self, method, params=None, *, read_timeout_s=None):
            return busy_envelope(running_s=300.0, budget_s=120.0)

    target = _registry(_BusyClient())

    # Act
    reply = target.dispatch("query_object", {"doc": "d", "name": "A"})

    # Assert
    detail = reply["detail"]
    assert detail["code"] == "bridge.busy"
    assert detail["data"]["started"] is False
    assert detail["data"]["running_s"] == 300.0
    assert detail["data"]["budget_s"] == 120.0
    assert "FreeCAD may be hung" in detail["message"]
    assert "Restart" in detail["message"]
