"""GUI proxy display precision: the proxy has no FreeCAD, so it keeps the value FreeCAD sent."""

from __future__ import annotations

import pytest

from freecad_buddy.adapters import export_oracle, export_verdict
from freecad_buddy.adapters.mcp_server import Capabilities, _to_call_result
from freecad_buddy.hosts.gui_external.entry import build_proxy_registry as _build_proxy_registry
from freecad_buddy.usecases import shim


def build_proxy_registry(client, caps):
    return _build_proxy_registry(client, caps, read_margin_s=5.0, queue_limit_s=60.0)


class _FakeClient:
    """Answers every RPC with the self-read envelope the FreeCAD listener would send."""

    def __init__(self, envelope: dict) -> None:
        self.envelope = envelope

    def call(self, method: str, params: dict | None = None, *, read_timeout_s=None) -> dict:
        return dict(self.envelope)


def _self_read_envelope(decimals: int) -> dict:
    return {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": {
            "source": {"volume": 1000.0, "is_mm": True},
            "volume_band": 0.5,
            "path": "part.stl",
            "banner": {},
        },
        "text": "",
        "display_decimals": decimals,
    }


def test_should_run_the_oracle_and_round_at_freecad_decimals_when_a_proxy_verifies_a_mesh(
    monkeypatch,
):
    # Arrange
    seen = {}

    def stl_oracle(path, expected_volume, volume_band, decimals, facet_counts=None):
        seen["decimals"] = decimals
        return {"oracle": "trimesh_stl", "checks": [], "ok": True}

    monkeypatch.setattr(shim, "display_decimals", lambda: 2)
    monkeypatch.setattr(export_oracle, "stl_oracle", stl_oracle)
    monkeypatch.setattr(
        export_oracle.StdlibStlOracle,
        "check",
        lambda _self, _path, _facet_counts=None: {
            "oracle": "stdlib_stl",
            "checks": [],
            "ok": True,
        },
    )
    monkeypatch.setattr(
        export_verdict,
        "assemble_export_verdict",
        lambda _legs, _facts, _banner: {
            "schema": "fcb.result-envelope/1",
            "status": "OK",
            "detail": None,
            "structured_content": {"measured": 999.123456},
            "text": "",
        },
    )
    registry = build_proxy_registry(
        _FakeClient(_self_read_envelope(4)), Capabilities(script_exec=False)
    )

    # Act
    result = _to_call_result(registry.dispatch("verify_export_stl", {"export_id": "e1"}))

    # Assert
    assert seen["decimals"] == 4
    assert result.structuredContent["structured_content"] == {"measured": 999.1235}


def test_should_send_the_tree_without_structured_content_when_the_proxy_serves_the_tree_tool():
    # Arrange
    import asyncio

    from mcp import types

    from freecad_buddy.hosts.gui_external.entry import build_proxy_server

    tree = "v [BODY] Body\n`-- v [PAD] Pad *tip"
    envelope = {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": {"doc": "fcb-doc:D", "total_objects": 3, "shown": 2},
        "text": "3 objects, 2 shown.",
        "text_blocks": [tree],
        "display_decimals": 2,
    }
    caps = Capabilities(script_exec=False)
    server = build_proxy_server(build_proxy_registry(_FakeClient(envelope), caps), caps)
    request = types.CallToolRequest(
        method="tools/call",
        params=types.CallToolRequestParams(name="query_tree_summary", arguments={"doc": "D"}),
    )

    # Act
    result = asyncio.run(server.request_handlers[types.CallToolRequest](request)).root

    # Assert
    assert result.structuredContent is None
    assert [block.text for block in result.content] == [f"OK: 3 objects, 2 shown.\n{tree}"]


@pytest.mark.parametrize(
    ("environ", "listed"),
    [({}, True), ({"FREECAD_BUDDY_SCRIPT_EXEC": "0"}, False)],
)
def test_should_follow_the_exec_switch_when_the_proxy_builds_its_registry(environ, listed):
    # Arrange
    caps = Capabilities.from_env(environ)

    # Act
    registry = build_proxy_registry(_FakeClient(_self_read_envelope(4)), caps)

    # Assert
    assert ("script_exec" in {method.name for method in registry.methods()}) is listed


def test_Should_carry_the_shared_instructions_When_the_gui_proxy_server_initializes():
    # Arrange
    from freecad_buddy.adapters.mcp_server import SERVER_INSTRUCTIONS
    from freecad_buddy.hosts.gui_external.entry import build_proxy_server

    caps = Capabilities(script_exec=False)
    target = build_proxy_server(
        build_proxy_registry(_FakeClient(_self_read_envelope(4)), caps), caps
    )

    # Act
    options = target.create_initialization_options()

    # Assert
    assert options.instructions == SERVER_INSTRUCTIONS


def test_Should_publish_read_only_hint_as_not_mutating_When_the_gui_proxy_lists_tools():
    # Arrange
    import asyncio

    from mcp import types

    from freecad_buddy.hosts.gui_external.entry import build_proxy_server
    from freecad_buddy.hosts.tool_catalog import SCRIPT_EXEC_SPEC, tool_specs

    caps = Capabilities(script_exec=True)
    server = build_proxy_server(
        build_proxy_registry(_FakeClient(_self_read_envelope(4)), caps), caps
    )
    catalog = {spec.name: spec.mutating for spec in [*tool_specs(), SCRIPT_EXEC_SPEC]}
    request = types.ListToolsRequest(method="tools/list")

    # Act
    result = asyncio.run(server.request_handlers[types.ListToolsRequest](request)).root

    # Assert
    listed = {tool.name: tool.annotations.readOnlyHint for tool in result.tools}
    assert listed == {name: not mutating for name, mutating in catalog.items()}
    assert listed["export_step"] is False
    assert listed["view_fit_viewport"] is False
    assert listed["verify_sketch"] is True
    assert listed["verify_recompute"] is True
