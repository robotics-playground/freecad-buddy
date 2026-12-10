"""The two ``run()`` functions wire the read margin AD-27 fixes: GUI +5 s, headless +0 s."""

from __future__ import annotations

import types

from freecad_buddy.hosts import rpc_proxy
from freecad_buddy.hosts.gui_external import entry as gui_entry
from freecad_buddy.hosts.headless import entry as headless_entry


class _Spy:
    def __init__(self) -> None:
        self.kwargs: dict = {}

    def __call__(self, client, caps, **kwargs):
        self.kwargs = kwargs
        return rpc_proxy.build_proxy_registry(client, caps, **kwargs)


class _NullThread:
    def __init__(self, *args, **kwargs) -> None:
        pass

    def start(self) -> None:
        pass


class _NullClient:
    pinned_record = None

    def __init__(self, *args, **kwargs) -> None:
        pass

    def pin(self):
        return None


def test_Should_pass_a_five_second_margin_When_the_gui_proxy_runs(monkeypatch):
    # Arrange
    spy = _Spy()
    monkeypatch.setattr(gui_entry, "RpcClient", _NullClient)
    monkeypatch.setattr(gui_entry, "build_proxy_registry", spy)
    monkeypatch.setattr(gui_entry, "threading", types.SimpleNamespace(Thread=_NullThread))
    monkeypatch.setattr(gui_entry.uvicorn.Server, "run", lambda self: None)

    # Act
    gui_entry.run(port=0)

    # Assert
    assert spy.kwargs["read_margin_s"] == 5.0


def test_Should_pass_no_margin_When_the_headless_front_runs(monkeypatch, tmp_path):
    # Arrange
    spy = _Spy()

    class _Worker:
        def poll(self):
            return None

    monkeypatch.setattr(headless_entry.subprocess, "Popen", lambda *a, **k: _Worker())
    monkeypatch.setattr(headless_entry, "_connect_worker", lambda worker: {"port": 1})
    monkeypatch.setattr(headless_entry, "RpcClient", _NullClient)
    monkeypatch.setattr(headless_entry, "build_proxy_registry", spy)
    monkeypatch.setattr(headless_entry, "default_audit_path", lambda: tmp_path / "audit.jsonl")
    monkeypatch.setattr(headless_entry, "configure_stderr_logging", lambda: None)
    monkeypatch.setattr(headless_entry, "shut_down_worker", lambda worker, client: 0)
    monkeypatch.setattr(
        headless_entry, "asyncio", types.SimpleNamespace(run=lambda coroutine: coroutine.close())
    )

    # Act
    code = headless_entry.run()

    # Assert
    assert code == 0
    assert spy.kwargs["read_margin_s"] == 0.0
