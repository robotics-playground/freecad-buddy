"""MCP surface over the method registry.

Builds the low-level ``mcp.server.lowlevel.Server`` and exposes ``tools/list`` and
``tools/call`` over a ``MethodRegistry``. Each tool carries a hand-authored ``inputSchema``,
the shared result-envelope ``outputSchema``, and a description. ``script_exec`` is surfaced
only when the startup capability record enables it. Mutating and exec calls are audit-logged
before and after execution; all logging goes to stderr.

A marshaled call that overruns its budget returns ``TIMEOUT`` while its body may still be
running, so ``tools/call`` also keeps a per-server document-suspect set: after such a timeout on
a mutating call the document is refused further mutations until a read on it returns ``OK``.
"""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import anyio
from mcp import types
from mcp.server.lowlevel import Server

from freecad_buddy.adapters.audit_log import AuditSink
from freecad_buddy.adapters.call_progress import dispatch_tool_call, surface_cancel
from freecad_buddy.adapters.rpc_dispatch import (
    MethodRegistry,
    RpcMethod,
    exec_digests,
    is_audited,
    wrote_own_audit,
)
from freecad_buddy.contracts import (
    DEFAULT_DISPLAY_DECIMALS,
    round_floats,
    summary_text,
    with_stale_text,
)
from freecad_buddy.usecases import confirm, view_fit
from freecad_buddy.usecases.capabilities import (
    AUTO_APPROVE_WARNING,
    SCRIPT_EXEC_UNATTENDED_VARIABLE,
    SCRIPT_EXEC_VARIABLE,
    SCRIPT_EXEC_WARNING,
    UNATTENDED_VARIABLE,
    Capabilities,
    auto_approve_enabled,
    exec_registered,
)

__all__ = ["Capabilities", "exec_registered", "build_server", "configure_stderr_logging"]

logger = logging.getLogger("freecad_buddy.mcp_server")

# Load the generated result-envelope schema rather than duplicating the status set inline.
_SCHEMA_PATH = Path(__file__).resolve().parents[1] / "contracts" / "jsonschema"
_ENVELOPE_SCHEMA_FILE = _SCHEMA_PATH / "result-envelope.schema.json"
try:
    _RESULT_ENVELOPE_SCHEMA: dict = json.loads(_ENVELOPE_SCHEMA_FILE.read_text(encoding="utf-8"))
except (OSError, ValueError) as exc:
    raise RuntimeError(
        f"result-envelope output schema is missing or malformed at {_ENVELOPE_SCHEMA_FILE}"
    ) from exc


SERVER_INSTRUCTIONS = "\n".join(
    [
        "FreeCAD Buddy drives a live FreeCAD document through typed tools. Tool families:",
        "- document_: create, open, save, close, list, recompute and undo documents.",
        "- query_: read-only facts: tree, objects, sketches, placement, dependencies, "
        "mass properties, screenshots, capabilities.",
        "- verify_: check shapes, sketches and recomputes against numbers.",
        "- export_ and verify_export_: write STEP, STL or 3MF, then check the written file.",
        "- sketch_: create sketches; add, remove and constrain geometry.",
        "- feature_: PartDesign bodies and features (pad, pocket, revolve, loft, sweep, hole, "
        "fillet, chamfer, pattern, mirror, datum) and their parameters; Part primitives (box, "
        "cylinder, cone, sphere, torus) and Part booleans (cut, fuse, common); freeze and "
        "unfreeze (GUI only).",
        "- preview_: dry-run a mutation before it is applied.",
        "- view_: fit the 3D viewport.",
        "",
        "Use a typed tool whenever one covers the operation. Before a build, make the sketch_, "
        "feature_, query_ and verify_ tools available in your client.",
        "",
        "script_exec is for the gaps listed in the freecad-scripting-idioms skill.",
        "",
        "Load these skills first: design-decomposition, freecad-sketcher, freecad-partdesign, "
        "verification-thinking.",
    ]
)


def configure_stderr_logging(level: int = logging.INFO) -> None:
    """Route all logging to stderr; stdout carries the stdio MCP protocol."""
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger("freecad_buddy")
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    # A library that logs through the module-level functions installs a root handler lazily; with
    # propagation on, every record would then reach stderr a second time.
    root.propagate = False


def _tool_for(method: RpcMethod) -> types.Tool:
    return types.Tool(
        name=method.name,
        description=method.description,
        inputSchema=method.input_schema or {"type": "object", "properties": {}},
        outputSchema=_RESULT_ENVELOPE_SCHEMA if method.structured_output else None,
        annotations=types.ToolAnnotations(readOnlyHint=not method.mutating),
    )


def registered_tools(registry: MethodRegistry, caps: Capabilities) -> list[types.Tool]:
    """Tools surfaced by ``tools/list``; ``script_exec`` is present only when enabled."""
    tools: list[types.Tool] = []
    for method in registry.methods():
        if method.internal:
            continue
        if method.name == "script_exec" and not exec_registered(caps):
            continue
        tools.append(_tool_for(method))
    return tools


def _generated_text(content: dict) -> str:
    """``summary_text`` of ``content``, with the stale sentence a tool appended for its warnings.

    The stale warnings are shown by that sentence, so the generic mirror leaves them out.
    """
    warnings = content.get("warnings") or []
    stale = [w for w in warnings if str(w.get("id", "")).startswith("stale.")]
    if not stale:
        return summary_text(content)
    others = [w for w in warnings if w not in stale]
    rest = {key: value for key, value in content.items() if key != "warnings"}
    if others:
        rest["warnings"] = others
    return with_stale_text(summary_text(rest), stale)


def _is_generated_text(text: object, content: dict) -> bool:
    return text == summary_text(content) or text == _generated_text(content)


def _to_call_result(envelope: dict, *, structured: bool = True) -> types.CallToolResult:
    """Wrap a result envelope as a ``CallToolResult``, flagging non-OK statuses as errors.

    Every float is rounded to the envelope's ``display_decimals``, so the JSON block and
    ``structuredContent`` carry the numbers the FreeCAD GUI shows; a ``text`` generated by
    ``summary_text`` is regenerated from the rounded content. Each ``text_blocks`` entry
    follows the JSON block as its own raw ``TextContent``. Neither key is part of the JSON block
    or ``structuredContent``.

    ``structured=False`` is for a tool that declares no ``outputSchema``: the result is one plain
    text block, ``_plain_text``, with no JSON block and no ``structuredContent``.
    """
    body = dict(envelope)
    text_blocks = body.pop("text_blocks", None) or []
    decimals = body.pop("display_decimals", DEFAULT_DISPLAY_DECIMALS)
    content = body.get("structured_content")
    generated = isinstance(content, dict) and _is_generated_text(body.get("text"), content)
    body = round_floats(body, decimals)
    if generated:
        body["text"] = _generated_text(body["structured_content"])
    is_error = envelope.get("status") != "OK"
    if not structured:
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=_plain_text(body, text_blocks))],
            isError=is_error,
        )
    text = json.dumps(body, separators=(",", ":"), ensure_ascii=False)
    return types.CallToolResult(
        content=[
            types.TextContent(type="text", text=text),
            *(types.TextContent(type="text", text=block) for block in text_blocks),
        ],
        structuredContent=body,
        isError=is_error,
    )


def _plain_text(body: dict, text_blocks: list[str]) -> str:
    """The envelope as text: a ``<STATUS>: <summary>`` line, a framing line, then each text block.

    A non-OK status shows ``detail.message`` in place of the summary.
    """
    detail = body.get("detail")
    message = detail.get("message") if isinstance(detail, dict) else None
    lines = [f"{body.get('status')}: {message or body.get('text', '')}"]
    framing = body.get("framing")
    if isinstance(framing, dict):
        lines.append(_framing_line(framing))
    return "\n".join(lines + list(text_blocks))


def _framing_line(framing: dict) -> str:
    fits = framing.get("fits")
    parts = ["fits" if fits is True else "does not fit" if fits is False else "unknown"]
    if framing.get("ratio") is not None:
        parts.append(f"ratio {framing['ratio']}")
    parts.append(str(framing.get("checked")))
    if framing.get("stale_reason"):
        parts.append(str(framing["stale_reason"]))
    return "framing: " + ", ".join(parts)


class _SuspectDocuments:
    """Document handles whose state is unknown because a call on them timed out.

    A ``doc``-less call gets its own slot so it cannot be confused with a handle. The event loop
    and the queue's worker threads both read and change it; set add, discard and lookup are atomic
    under the GIL.
    """

    def __init__(self) -> None:
        self._docs: set[str] = set()
        self._no_doc = False

    def is_suspect(self, doc) -> bool:
        if doc is None:
            return self._no_doc
        return isinstance(doc, str) and doc in self._docs

    def mark(self, doc) -> None:
        if doc is None:
            self._no_doc = True
        elif isinstance(doc, str):
            self._docs.add(doc)

    def clear(self, doc) -> None:
        if doc is None:
            self._no_doc = False
        elif isinstance(doc, str):
            self._docs.discard(doc)


def _is_marshal_timeout(envelope: dict) -> bool:
    if envelope.get("status") != "TIMEOUT":
        return False
    detail = envelope.get("detail")
    data = detail.get("data") if isinstance(detail, dict) else None
    return bool(isinstance(data, dict) and data.get("marshal_timeout"))


def _with_suspect_message(envelope: dict, *, marked_suspect: bool) -> dict:
    """Restate a marshal ``TIMEOUT`` so the operator reads the consequence, not just the budget.

    ``marked_suspect`` selects the wording: a mutating call leaves the document refused until a
    read clears it, while a read that timed out only leaves a body still running.
    """
    detail = envelope.get("detail")
    if not isinstance(detail, dict):
        return envelope
    consequence = (
        "the document is now suspect: do not blind-retry, run a query_* read first to confirm "
        "the document still responds"
        if marked_suspect
        else "no mutation was attempted, so the document is not marked suspect"
    )
    amended = dict(envelope)
    amended_detail = dict(detail)
    amended_detail["message"] = (
        f"{detail.get('message') or 'marshaled call timed out'}; "
        f"the body may still be running and {consequence}"
    )
    amended["detail"] = amended_detail
    return amended


def build_server(
    registry: MethodRegistry,
    caps: Capabilities,
    audit: AuditSink,
    *,
    name: str = "freecad-buddy",
) -> Server:
    """Wire the low-level MCP ``Server``: ``tools/list`` and ``tools/call`` over the registry."""
    if exec_registered(caps):
        logger.warning(SCRIPT_EXEC_WARNING)
    if auto_approve_enabled(caps):
        logger.warning(AUTO_APPROVE_WARNING)
    # The mutation gate and the camera fit write their own records through this sink; the handlers
    # the registry holds take no sink argument of their own.
    confirm.set_approval_sink(audit)
    view_fit.set_audit_sink(audit)

    server: Server = Server(name, instructions=SERVER_INSTRUCTIONS)
    suspect = _SuspectDocuments()

    @server.list_tools()
    async def _list_tools() -> list[types.Tool]:
        return registered_tools(registry, caps)

    @server.call_tool()
    async def _call_tool(tool_name: str, arguments: dict) -> types.CallToolResult:
        args = arguments if isinstance(arguments, dict) else {}
        doc = args.get("doc")

        if tool_name == "script_exec" and not exec_registered(caps):
            # Unreachable via tools/list, but still fail closed and audit the denied attempt.
            _audit_safe(audit.before, "exec", tool_name, doc, args)
            envelope = _denied_exec_envelope()
            _audit_safe(audit.after, "exec", tool_name, doc, args, envelope.get("status"))
            return _to_call_result(envelope)

        method = registry.get(tool_name)
        structured = method is None or method.structured_output
        mutating = bool(method is not None and method.mutating)
        audited = method is not None and is_audited(method)
        event = method.audit_event if method is not None else "mutation"

        if doc is not None and not isinstance(doc, str):
            if audited:
                _audit_safe(audit.before, event, tool_name, None, args)
            envelope = _invalid_input_envelope("doc handle must be a string")
            if audited:
                _audit_safe(audit.after, event, tool_name, None, args, envelope.get("status"))
            return _to_call_result(envelope, structured=structured)

        if mutating and suspect.is_suspect(doc):
            _audit_safe(audit.before, event, tool_name, doc, args)
            envelope = _suspect_refusal()
            _audit_safe(audit.after, event, tool_name, doc, args, envelope.get("status"))
            return _to_call_result(envelope, structured=structured)

        # A mutating call's pair is written after dispatch so a bracketed mutation, which wrote
        # its own joinable pair, gets no second one. script_exec (mutating, but its own bracket
        # writes no lines) and every non-mutating audited call (preview_dry_run) record their
        # `before` line ahead of execution, so the line survives a call that never returns.
        before_first = audited and (not mutating or event == "exec")
        if before_first:
            _audit_safe(audit.before, event, tool_name, doc, args)
        # Calls overlap, so a mutation that passed the check above may wait in the queue while an
        # earlier call on the same document times out; the queue asks again at its turn, and the
        # timed-out call records its mark before it frees the queue.
        try:
            envelope = await dispatch_tool_call(
                server,
                registry,
                tool_name,
                args,
                before_send=lambda: (
                    _suspect_refusal() if mutating and suspect.is_suspect(doc) else None
                ),
                after_send=lambda answer: _note_answer(suspect, doc, mutating, answer),
            )
        except anyio.get_cancelled_exc_class():
            # No answer came back, so the call was never sent; close the pair that was opened.
            if before_first:
                _audit_safe(audit.after, event, tool_name, doc, args, None)
            raise
        if _is_marshal_timeout(envelope):
            if mutating:
                suspect.mark(doc)
            envelope = _with_suspect_message(envelope, marked_suspect=mutating)
        elif method is not None and not mutating and envelope.get("status") == "OK":
            suspect.clear(doc)
        if audited and not (mutating and wrote_own_audit(envelope)):
            if not before_first:
                _audit_safe(audit.before, event, tool_name, doc, args)
            digests = exec_digests(envelope) if event == "exec" else (None, None)
            _audit_safe(audit.after, event, tool_name, doc, args, envelope.get("status"), *digests)
        await surface_cancel()
        return _to_call_result(envelope, structured=structured)

    return server


def _audit_safe(fn, *args) -> None:
    """Run an audit write, logging (never raising) if the write fails.

    A failed audit write is reported to stderr but never converts a completed tool call
    into a raised exception.
    """
    try:
        fn(*args)
    except Exception:  # noqa: BLE001 - audit failure must not break the tool-call boundary
        logger.exception("audit write failed")


def _note_answer(suspect: _SuspectDocuments, doc, mutating: bool, answer: dict) -> None:
    """Record a call's effect on the suspect set while the queue is still held.

    The same two rules run again after the dispatch returns, for a registry without a queue.
    """
    if _is_marshal_timeout(answer):
        if mutating:
            suspect.mark(doc)
    elif not mutating and answer.get("status") == "OK":
        suspect.clear(doc)


def _suspect_refusal() -> dict:
    return _invalid_input_envelope(
        "document-suspect: a prior call timed out on this document and its body may "
        "still be running; run a query_* read to confirm the document still responds "
        "before mutating"
    )


def _invalid_input_envelope(message: str) -> dict:
    from freecad_buddy.contracts import mirror_text

    structured: dict = {}
    return {
        "schema": "fcb.result-envelope/1",
        "status": "INVALID_INPUT",
        "detail": {"code": "INVALID_INPUT", "message": message, "data": {}},
        "structured_content": structured,
        "text": mirror_text(structured),
    }


def _denied_exec_envelope() -> dict:
    return _invalid_input_envelope(
        f"script_exec is off: {SCRIPT_EXEC_VARIABLE} or the ScriptExec preference turned it off, "
        f"or {UNATTENDED_VARIABLE}=1 is set without {SCRIPT_EXEC_UNATTENDED_VARIABLE}=1"
    )


async def serve_stdio(server: Server) -> None:
    """Serve the MCP ``Server`` over stdio; stdout carries protocol, logs go to stderr."""
    from mcp.server.stdio import stdio_server

    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


__all__ = [
    "SERVER_INSTRUCTIONS",
    "Capabilities",
    "build_server",
    "configure_stderr_logging",
    "exec_registered",
    "registered_tools",
    "serve_stdio",
]
