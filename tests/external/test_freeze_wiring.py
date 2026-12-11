"""The GUI hosts wire the GUI session (AD-38, D-4): the addon and the GUI proxy, no FreeCAD.

The addon must give one ``GuiSession`` to both the catalog and the AD-5 bracket, and the GUI
proxy must list the freeze tools. Each test stops the host before it serves anything.
"""

from __future__ import annotations

import pytest

from freecad_buddy.usecases import transaction
from freecad_buddy.usecases.operator_settings import PreferenceValues


class _Stop(Exception):
    """Ends ``run`` once the registry is built, before uvicorn starts."""


def test_Should_give_one_gui_session_to_the_catalog_and_the_bracket_When_the_bridge_starts(
    monkeypatch, tmp_path, stub_qt
):
    # Arrange
    from freecad_buddy.hosts.gui_addon import bootstrap
    from freecad_buddy.hosts.gui_addon.gui_session import GuiSession

    built = {}

    class _FakeListener:
        def __init__(self, *args, **kwargs):
            pass

        def start_threaded(self):
            return ("127.0.0.1", 1234)

    def record_handlers(*args, **kwargs):
        built.update(kwargs)

    monkeypatch.setenv("FREECAD_BUDDY_LOG_FILE", str(tmp_path / "addon.log"))
    monkeypatch.setenv("FREECAD_BUDDY_WORKDIR", str(tmp_path / "workdir"))
    monkeypatch.setattr(transaction, "_GUI_SESSION", None)
    monkeypatch.setattr(bootstrap, "build_inline_handlers", record_handlers)
    monkeypatch.setattr(bootstrap, "RpcListener", _FakeListener)
    monkeypatch.setattr(bootstrap, "_register_shutdown", lambda: None)
    monkeypatch.setattr(bootstrap, "_apply_operator_settings", lambda: PreferenceValues())
    monkeypatch.setattr(bootstrap, "_start_mcp_proxy", lambda _uv: None)
    monkeypatch.setattr(bootstrap, "_listener", None)

    # Act
    try:
        bootstrap.start_bridge()
    finally:
        bootstrap._listener = None

    # Assert
    assert isinstance(built.get("gui_session"), GuiSession)
    assert transaction._GUI_SESSION is built["gui_session"]


def test_Should_list_the_freeze_tools_When_the_gui_proxy_builds_its_registry(monkeypatch):
    # Arrange
    from freecad_buddy.hosts.gui_external import entry

    built = {}

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def pin(self):
            return None

    def record_registry(*args, **kwargs):
        built.update(kwargs)
        raise _Stop

    monkeypatch.setattr(entry, "RpcClient", _FakeClient)
    monkeypatch.setattr(entry, "exit_when_freecad_exits", lambda *_args: None)
    monkeypatch.setattr(entry, "build_proxy_registry", record_registry)

    # Act
    act = lambda: entry.run(port=0)  # noqa: E731

    # Assert
    with pytest.raises(_Stop):
        act()
    assert built.get("gui") is True
