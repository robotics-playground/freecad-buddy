"""Progress notifications, cancel-while-queued and async dispatch at the queue owner (AD-27)."""

from __future__ import annotations

import asyncio
import json
import socket
import threading
import time
from types import SimpleNamespace

import anyio
import pytest
import uvicorn
from mcp import types
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared.memory import create_connected_server_and_client_session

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


@pytest.fixture(autouse=True)
def _fast_ticks(monkeypatch):
    monkeypatch.setattr(call_progress, "PROGRESS_INTERVAL_S", INTERVAL_S)
    monkeypatch.delenv(SCRIPT_EXEC_MAX_TIMEOUT_VARIABLE, raising=False)


def _registry(client, *, margin=5.0, queue_limit=60.0):
    return build_proxy_registry(
        client, Capabilities(script_exec=True), read_margin_s=margin, queue_limit_s=queue_limit
    )


class _CountingClient:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def call(self, method, params=None, *, read_timeout_s=None):
        self.calls.append(method)
        return _ok()


def _cancel_after_loop_turns(front: str, turns: int, tmp_path, tool, args):
    """Cancel a script_exec ``turns`` loop turns after it was sent, over a real SDK session."""
    client = _CountingClient()
    audit_path = tmp_path / f"audit-{front}-{turns}.jsonl"
    registry = _registry(client, margin=0.0)
    if front == "headless":
        server = build_server(registry, Capabilities(script_exec=True), AuditSink(audit_path))
    else:
        server = build_proxy_server(registry, Capabilities(script_exec=True))
    outcome = {"session": "alive"}

    async def scenario():
        async with create_connected_server_and_client_session(server) as session:
            await session.list_tools()
            call = asyncio.ensure_future(
                session.call_tool(tool, args)
            )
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
        asyncio.run(asyncio.wait_for(scenario(), 15))
    except BaseException:  # noqa: BLE001
        outcome["session"] = "dead"
    audit_lines = audit_path.read_text(encoding="utf-8").splitlines() if audit_path.exists() else []
    return len(client.calls), len(audit_lines), outcome["session"]



import json as _json
@pytest.mark.parametrize("tool,args", [("script_exec", {"doc": "A", "code": "1"}), ("document_object_delete", {"doc": "A", "objects": ["Box"]})])
def test_probe(tmp_path, tool, args):
    rows = {t: _cancel_after_loop_turns("headless", t, tmp_path, tool, args) for t in range(30)}
    bad = {t: r for t, r in rows.items() if r[0] == 1 and r[1] != 2}
    verdicts = []
    for t in range(30):
        p = tmp_path / f"audit-headless-{t}.jsonl"
        if p.exists():
            recs = [_json.loads(l) for l in p.read_text().splitlines()]
            verdicts.append((t, rows[t][0], [r.get("verify_verdict", "-") for r in recs]))
    print("\nPROBE", tool, "sent-without-pair:", bad)
    print("PROBE", tool, "sent=1 with null after verdict:", [v for v in verdicts if v[1] == 1 and None in v[2]])
    assert bad == {}
