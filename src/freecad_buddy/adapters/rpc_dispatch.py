"""Method registry and the single dispatch error boundary.

``dispatch`` is the one place use-case exceptions become ``ResultEnvelope`` statuses from the
closed set: validation errors map to ``INVALID_INPUT``, a marshal timeout to ``TIMEOUT``,
FreeCAD/recompute failures and anything unexpected to ``RECOMPUTE_ERROR``. The exception
class, message, and a truncated traceback are attached, and the traceback is also written to
stderr. ``dispatch`` never raises across the boundary.
"""

from __future__ import annotations

import logging
import sys
import traceback
from dataclasses import dataclass, field
from typing import Callable

from freecad_buddy.adapters.marshal import MarshalBusy, MarshalTimeout
from freecad_buddy.adapters.rpc_client import bridge_busy_envelope
from freecad_buddy.contracts import ResultEnvelope, mirror_text
from freecad_buddy.usecases import shim
from freecad_buddy.usecases.documents import CodedValidationError, ValidationError

logger = logging.getLogger("freecad_buddy.dispatch")

_TRACEBACK_LIMIT = 4000

# Client-error classes: expected traffic (bad handle/object/path/param). These log a single line,
# not a traceback — only unexpected faults spill a full stack to stderr/addon.log.
_EXPECTED_CLIENT_STATUSES = frozenset({"INVALID_INPUT", "TIMEOUT"})


@dataclass(frozen=True)
class RpcMethod:
    """A dispatchable use-case entry: its name, handler, input schema, and audit metadata."""

    name: str
    handler: Callable[..., ResultEnvelope]
    input_schema: dict = field(default_factory=dict)
    description: str = ""
    timeout_s: float = 30.0
    mutating: bool = False
    audit_event: str = "mutation"
    internal: bool = False
    # False for a tool whose payload travels in ``text_blocks``: it declares no ``outputSchema``
    # and sends no ``structuredContent``, because a client that finds ``structuredContent`` (Claude
    # Code) shows the agent only that and drops every content block.
    structured_output: bool = True
    # The run budget of one call, derived from its params. ``None``: ``timeout_s`` is the budget.
    # Raises ``ValidationError`` for a value the call may not use.
    budget: Callable[[dict], float] | None = None

    def run_budget_s(self, params: dict) -> float:
        """The seconds this call may run once sent."""
        return self.timeout_s if self.budget is None else self.budget(params)


# Tools whose calls are audited despite carrying ``mutating=False``. ``preview_dry_run`` mutates
# only a throwaway copy, so it is not a mutation, yet AD-10 requires every preview to be recorded.
_AUDITED_NON_MUTATING_EVENTS = frozenset({"preview"})


def is_audited(method: RpcMethod) -> bool:
    """Whether a call to ``method`` writes before/after audit records.

    Every mutating tool is audited, plus ``script_exec`` and every tool whose ``audit_event`` names
    a non-mutating event the audit log must still carry.
    """
    return bool(
        method.mutating
        or method.name == "script_exec"
        or method.audit_event in _AUDITED_NON_MUTATING_EVENTS
    )


def wrote_own_audit(envelope: ResultEnvelope) -> bool:
    """Whether the call behind ``envelope`` already wrote its own before/after audit pair.

    An envelope carrying a ``mutation`` block came out of ``run_mutation``, which writes the pair
    itself with the full-parameter digest and the real fingerprints. A second pair from the
    adapter would carry a different digest and no fingerprints, and could not be joined.

    A mutating call that times out returns the marshal's ``TIMEOUT`` envelope, which carries no
    ``mutation`` block, so the adapter writes its own pair. If the abandoned body later finishes,
    the bracket writes its own pair too. Both are true records of what happened.
    """
    content = envelope.get("structured_content")
    return isinstance(content, dict) and isinstance(content.get("mutation"), dict)


def exec_digests(envelope: ResultEnvelope) -> tuple[str | None, str | None]:
    """The ``(fingerprint_before, fingerprint_after)`` digests a ``script_exec`` result carries.

    ``script_exec`` writes no audit line itself (the dispatch boundary does), so its ``after`` line
    reads both digests from the result. A result without them, such as a ``TIMEOUT`` envelope,
    gives ``None`` for each.
    """
    content = envelope.get("structured_content")
    if not isinstance(content, dict):
        return None, None
    before, after = content.get("fingerprint_before"), content.get("fingerprint_after")
    return (
        before if isinstance(before, str) else None,
        after if isinstance(after, str) else None,
    )


def _refusal_code(exc: BaseException) -> str | None:
    """The ``detail.code`` a project refusal names, or ``None`` for any other exception.

    A stdlib or user exception may carry a ``code`` of any type (``OSError`` has an int), which
    would break the envelope schema, so only ``CodedValidationError`` is read.
    """
    if isinstance(exc, CodedValidationError) and isinstance(exc.code, str) and exc.code:
        return exc.code
    return None


def busy_envelope(running_s: float | None = None, budget_s: float | None = None) -> ResultEnvelope:
    """A ``TIMEOUT`` for a call that never ran because an earlier call still runs (AD-27).

    ``earlier_call_running`` tells the proxy that FreeCAD answered, so this is not a handshake
    refusal and does not count toward the hung-FreeCAD hint. ``running_s`` and ``budget_s`` say how
    long the earlier call has run and what its budget was. Past twice its budget the message names
    a possibly hung FreeCAD, the same threshold as the headless worker quarantine.
    """
    message = (
        "An earlier call is still running in FreeCAD. This call was not started. "
        "Send it again after the earlier call ends."
    )
    hung = running_s is not None and budget_s is not None and running_s > 2 * budget_s
    if hung:
        message += (
            f" The earlier call has run {running_s:.0f} s, past twice its {budget_s:g} s budget: "
            "FreeCAD may be hung. Restart it if this continues."
        )
    envelope = bridge_busy_envelope(message)
    data = envelope["detail"]["data"]  # type: ignore[index]
    data["earlier_call_running"] = True
    if running_s is not None and budget_s is not None:
        data["running_s"] = round(running_s, 1)
        data["budget_s"] = budget_s
    return envelope


def _error_envelope(status: str, exc: BaseException, *, unexpected: bool = False) -> ResultEnvelope:
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    # A client error (INVALID_INPUT — unknown handle/object/path, bad param) is expected traffic,
    # not a fault: log it as one scannable line, and reserve the full traceback (stderr + addon.log)
    # for the RECOMPUTE_ERROR/WORKER_CRASHED class so the error channel stays readable.
    if unexpected or status not in _EXPECTED_CLIENT_STATUSES:
        sys.stderr.write(tb)
    else:
        logger.info("%s: %s", status, str(exc) or type(exc).__name__)
    data: dict = {"exception": type(exc).__name__, "traceback": tb[:_TRACEBACK_LIMIT]}
    if unexpected:
        data["unexpected"] = True
    detail = {
        "code": _refusal_code(exc) or status,
        "message": str(exc) or type(exc).__name__,
        "data": data,
    }
    structured: dict = {}
    return {
        "schema": "fcb.result-envelope/1",
        "status": status,  # type: ignore[typeddict-item]
        "detail": detail,  # type: ignore[typeddict-item]
        "structured_content": structured,
        "text": mirror_text(structured),
    }


class MethodRegistry:
    """Registers ``RpcMethod``s and dispatches by name through the error boundary."""

    def __init__(self) -> None:
        self._methods: dict[str, RpcMethod] = {}

    def register(self, method: RpcMethod) -> None:
        self._methods[method.name] = method

    def get(self, name: str) -> RpcMethod | None:
        return self._methods.get(name)

    def names(self) -> list[str]:
        return list(self._methods.keys())

    def methods(self) -> list[RpcMethod]:
        return list(self._methods.values())

    def dispatch(self, name: str, params: dict) -> ResultEnvelope:
        """Invoke a registered method, mapping any exception onto the closed status set.

        The envelope carries ``display_decimals`` read when the call ran. An envelope that already
        carries one keeps it: the GUI proxy has no FreeCAD, so it keeps the value FreeCAD stamped.
        """
        envelope = self._invoke(name, params)
        envelope.setdefault("display_decimals", shim.display_decimals())
        return envelope

    def _invoke(self, name: str, params: dict) -> ResultEnvelope:
        method = self._methods.get(name)
        if method is None:
            return _error_envelope("INVALID_INPUT", ValidationError(f"unknown method: {name}"))
        try:
            return method.handler(**params)
        except ValidationError as exc:
            return _error_envelope("INVALID_INPUT", exc)
        except MarshalBusy as busy:
            return busy_envelope(busy.running_s, busy.budget_s)
        except MarshalTimeout as exc:
            # A timed-out call may still be running, so the session stays document-suspect until
            # a fingerprint check confirms state.
            envelope = _error_envelope("TIMEOUT", exc)
            envelope["detail"]["data"]["marshal_timeout"] = True  # type: ignore[index]
            envelope["detail"]["data"]["maybe_still_running"] = True  # type: ignore[index]
            return envelope
        except (TypeError, ValueError, KeyError) as exc:
            # Bad params shape reaching a handler is caller-side invalid input.
            return _error_envelope("INVALID_INPUT", exc)
        except Exception as exc:  # noqa: BLE001 - single boundary: nothing raises past here
            return _error_envelope("RECOMPUTE_ERROR", exc, unexpected=True)
