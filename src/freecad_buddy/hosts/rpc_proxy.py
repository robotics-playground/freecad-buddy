"""Proxy registry shared by the hosts that reach FreeCAD over RPC.

The GUI-external server and the headless front both serve the catalog's tool surface from a
process without FreeCAD and forward each call to a listener. This module holds no transport, so
the stdio front does not load the HTTP server stack.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

from freecad_buddy.adapters import export_oracle, export_verdict
from freecad_buddy.adapters.rpc_client import RpcClient
from freecad_buddy.adapters.rpc_dispatch import MethodRegistry, RpcMethod
from freecad_buddy.contracts import DEFAULT_DISPLAY_DECIMALS, ResultEnvelope, mirror_text
from freecad_buddy.hosts.tool_catalog import SCRIPT_EXEC_SPEC, ToolSpec, tool_specs
from freecad_buddy.usecases.capabilities import Capabilities, exec_registered

# Mesh verifiers whose oracle legs (trimesh/lib3mf) must run in this external process, never in
# FreeCAD (AD-9/AD-12). The proxy RPCs only the FreeCAD self-read leg and assembles locally.
_MESH_VERIFY_SELF_READ = {
    "verify_export_stl": "export_self_read_stl",
    "verify_export_3mf": "export_self_read_3mf",
}


class CallQueue:
    """The one queue of a process that owns an ``RpcClient`` (AD-27).

    FreeCAD gets one call at a time. A call that has waited ``limit_s`` for its turn is refused
    locally with ``bridge.busy``; it was never sent, so nothing is quarantined and the caller may
    send it again. The queue is not first-in first-out: the lock hands its turn to any waiter.
    """

    def __init__(self, limit_s: float) -> None:
        self._limit_s = limit_s
        self._lock = threading.Lock()

    def run(self, send: Callable[[], ResultEnvelope]) -> ResultEnvelope:
        """Run ``send`` when its turn comes, or return the ``bridge.busy`` refusal."""
        if not self._lock.acquire(timeout=self._limit_s):
            return _bridge_busy(self._limit_s)
        try:
            return send()
        finally:
            self._lock.release()


def _bridge_busy(limit_s: float) -> ResultEnvelope:
    structured: dict = {}
    return {
        "schema": "fcb.result-envelope/1",
        "status": "TIMEOUT",
        "detail": {
            "code": "bridge.busy",
            "message": (
                f"the bridge is busy: this call waited {limit_s:g} s behind an earlier call and "
                "was not sent. Nothing ran; send it again later."
            ),
            "data": {"started": False},
        },
        "structured_content": structured,
        "text": mirror_text(structured),
    }


def _mesh_verify_proxy_handler(
    client: RpcClient, queue: CallQueue, spec: ToolSpec, read_margin_s: float
):
    """Handler for a mesh verifier: RPC the FreeCAD self-read leg, run oracles here, assemble.

    This process has no FreeCAD, so the display precision comes from the self-read envelope.
    """
    tool_name = spec.name
    fmt = "stl" if tool_name.endswith("stl") else "3mf"
    self_read_method = _MESH_VERIFY_SELF_READ[tool_name]

    def handler(**params):
        read_timeout_s = spec.run_budget_s(params) + read_margin_s
        self_read = queue.run(
            lambda: client.call(self_read_method, params, read_timeout_s=read_timeout_s)
        )
        if self_read.get("status") != "OK":
            return self_read
        facts = self_read["structured_content"]
        source = facts["source"]
        band = facts["volume_band"]
        path = facts["path"]
        decimals = self_read.get("display_decimals", DEFAULT_DISPLAY_DECIMALS)
        if fmt == "stl":
            oracle_legs = [
                export_oracle.safe_oracle(
                    "trimesh_stl",
                    lambda: export_oracle.stl_oracle(
                        path, source["volume"], band, decimals, facts.get("facet_counts")
                    ),
                ),
                export_oracle.safe_oracle(
                    "stdlib_stl",
                    lambda: export_oracle.StdlibStlOracle().check(path, facts.get("facet_counts")),
                ),
            ]
        else:
            oracle_legs = [
                export_oracle.safe_oracle(
                    "lib3mf",
                    lambda: export_oracle.mesh3mf_oracle(
                        path,
                        source["is_mm"],
                        source["volume"],
                        band,
                        decimals,
                        facts.get("objects"),
                    ),
                ),
            ]
        envelope = export_verdict.assemble_export_verdict(oracle_legs, facts, facts["banner"])
        envelope["display_decimals"] = decimals
        return envelope

    return handler


def build_proxy_registry(
    client: RpcClient, caps: Capabilities, *, read_margin_s: float, queue_limit_s: float
) -> MethodRegistry:
    """Build a registry whose handlers forward each call to the listener via ``client``.

    Most tools forward wholesale; the mesh verifiers run their third-party oracle legs in this
    process and RPC only the FreeCAD self-read leg (AD-9). ``RpcClient.call`` never raises, so
    every proxy handler returns a wire envelope directly. One ``CallQueue`` serializes the shared
    client. A sent call is read for its run budget plus ``read_margin_s`` (AD-27): the GUI proxy
    adds a margin so the listener's own timeout answers first, the headless front adds none.
    """
    queue = CallQueue(queue_limit_s)
    methods = MethodRegistry()

    def make(spec: ToolSpec):
        def handler(**params):
            # A refused budget raises ValidationError, which dispatch maps to INVALID_INPUT
            # before the call takes a place in the queue.
            read_timeout_s = spec.run_budget_s(params) + read_margin_s
            return queue.run(lambda: client.call(spec.name, params, read_timeout_s=read_timeout_s))

        return handler

    specs = list(tool_specs())
    if exec_registered(caps):
        specs.append(SCRIPT_EXEC_SPEC)

    for spec in specs:
        if spec.name in _MESH_VERIFY_SELF_READ:
            handler = _mesh_verify_proxy_handler(client, queue, spec, read_margin_s)
        else:
            handler = make(spec)
        methods.register(
            RpcMethod(
                name=spec.name,
                handler=handler,
                input_schema=spec.input_schema,
                description=spec.description,
                timeout_s=spec.timeout_s,
                mutating=spec.mutating,
                audit_event=spec.audit_event,
                structured_output=spec.structured_output,
                budget=spec.budget,
            )
        )
    return methods
