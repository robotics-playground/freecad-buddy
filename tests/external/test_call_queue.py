"""Proxy call queue, bridge.busy refusal and per-call run budgets (AD-27, AD-4)."""

from __future__ import annotations

import threading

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


@pytest.mark.parametrize("timeout_s", [601, 0, -5])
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
