"""``feature_freeze`` and ``feature_unfreeze`` (AD-38): an idempotent ``Std_ToggleFreeze``.

Gui-free: the selection and the command go through the host-injected ``GuiSessionPort``. A call is
its own audited step outside the AD-5 bracket. ``Std_ToggleFreeze`` opens its own transaction,
and a freeze is a status bit that no fingerprint, snapshot or abort sees, so a bracket here would
prove nothing.
"""

from __future__ import annotations

import logging

from freecad_buddy.contracts import FreezeObject, FreezeResult, GuiSessionPort, ResultEnvelope
from freecad_buddy.usecases import shim
from freecad_buddy.usecases.documents import DocumentRegistry, ValidationError

logger = logging.getLogger("freecad_buddy.usecases.freeze")

TOGGLE_COMMAND = "Std_ToggleFreeze"
NOT_APPLIED_CODE = "freeze.not_applied"
TASK_DIALOG_CODE = "freeze.task_dialog_open"

_ERROR_STATES = frozenset({"Error", "Invalid"})


def feature_freeze(
    registry: DocumentRegistry,
    port: GuiSessionPort,
    doc: str | None = None,
    objects: list | None = None,
) -> ResultEnvelope:
    """Freeze ``objects`` so FreeCAD skips them on recompute.

    :raises ValidationError: ``objects`` is empty or malformed, or names an unknown object.
    """
    return _set_frozen(registry, port, doc, objects, frozen=True)


def feature_unfreeze(
    registry: DocumentRegistry,
    port: GuiSessionPort,
    doc: str | None = None,
    objects: list | None = None,
) -> ResultEnvelope:
    """Unfreeze ``objects``; each one unfrozen joins the unverified set (decision 50).

    :raises ValidationError: ``objects`` is empty or malformed, or names an unknown object.
    """
    return _set_frozen(registry, port, doc, objects, frozen=False)


def _set_frozen(
    registry: DocumentRegistry,
    port: GuiSessionPort,
    doc: str | None,
    objects: list | None,
    frozen: bool,
) -> ResultEnvelope:
    names = _requested_names(objects)

    def run(handle: str, document: object) -> ResultEnvelope:
        if port.task_dialog_open():
            return _task_dialog_refusal()
        unknown = [name for name in names if document.getObject(name) is None]
        if unknown:
            raise ValidationError(f"unknown object: {', '.join(unknown)}")
        errors = {
            name: document.getObject(name).getStatusString()
            for name in names
            if _in_error(document.getObject(name))
        }
        differ = [
            name
            for name in names
            if name not in errors and shim.is_frozen(document.getObject(name)) != frozen
        ]
        if differ:
            _toggle(port, document, differ)
        not_applied = [
            name for name in differ if shim.is_frozen(document.getObject(name)) != frozen
        ]
        toggled = [name for name in differ if name not in not_applied]
        if not frozen:
            # Unfreeze leaves the object Touched; the set's close rebuilds and verifies it once.
            registry.mark_unverified(handle, toggled, document)
        result: FreezeResult = {
            "doc": handle,
            "objects": [
                _object_entry(document, name, errors.get(name), name in toggled) for name in names
            ],
            "frozen": shim.frozen_objects(document),
            "unverified": registry.unverified(handle, document),
        }
        if not_applied:
            return _not_applied_envelope(result, not_applied, toggled, frozen)
        return {
            "schema": "fcb.result-envelope/1",
            "status": "OK",
            "detail": None,
            "structured_content": result,
            "text": _summary(result, frozen),
        }

    return registry.with_document(doc, run)


def _requested_names(objects: object) -> list[str]:
    """The requested Names in request order, each once."""
    if (
        not isinstance(objects, list)
        or not objects
        or not all(isinstance(name, str) and name for name in objects)
    ):
        raise ValidationError("objects must be a non-empty list of object names")
    return list(dict.fromkeys(objects))


def _in_error(obj: object) -> bool:
    return any(token in _ERROR_STATES for token in list(getattr(obj, "State", None) or []))


def _toggle(port: GuiSessionPort, document: object, names: list[str]) -> None:
    """Run ``Std_ToggleFreeze`` once on exactly ``names``, then give the human's selection back.

    The command toggles the complete selection of every document, so the selection must hold
    nothing else when it runs. A failed restore is logged, never raised: the toggle has already
    applied, and the re-read must still report it.
    """
    state = port.capture(document)
    try:
        port.select_only(document, names)
        port.run_command(TOGGLE_COMMAND)
    finally:
        try:
            port.restore(state, document, modified=False)
        except Exception:  # noqa: BLE001 - the selection is advisory; the freeze state is not
            logger.warning("could not restore the GUI selection after a freeze", exc_info=True)


def _object_entry(
    document: object, name: str, error_text: str | None, toggled: bool
) -> FreezeObject:
    if error_text is not None:
        return {"name": name, "state": "error", "status": error_text, "toggled": False}
    state = "frozen" if shim.is_frozen(document.getObject(name)) else "unfrozen"
    return {"name": name, "state": state, "status": None, "toggled": toggled}


def _summary(result: FreezeResult, frozen: bool) -> str:
    entries = result["objects"]
    toggled = [entry["name"] for entry in entries if entry["toggled"]]
    errors = [entry["name"] for entry in entries if entry["state"] == "error"]
    unchanged = len(entries) - len(toggled) - len(errors)
    verb, state = ("Froze", "frozen") if frozen else ("Unfroze", "unfrozen")
    parts = [f"{verb} {len(toggled)} object(s)" + (f": {', '.join(toggled)}" if toggled else "")]
    if unchanged:
        parts.append(f"{unchanged} already {state}")
    if errors:
        parts.append(f"not toggled, in error: {', '.join(errors)}")
    text = "; ".join(parts) + "."
    if toggled and not frozen:
        text += (
            " They joined the unverified set: the next call that recomputes rebuilds and verifies"
            " them, and document_recompute does it now."
        )
    return text


def _task_dialog_refusal() -> ResultEnvelope:
    """Refuse while the human edits an object in a task dialog; nothing was touched.

    ``Std_ToggleFreeze`` commits the transaction of that edit, in any document, so the human's
    Cancel would no longer revert it.
    """
    message = (
        "a task dialog is open in FreeCAD (the human is editing an object), and "
        f"{TOGGLE_COMMAND} would commit that edit"
    )
    return {
        "schema": "fcb.result-envelope/1",
        "status": "INVALID_INPUT",
        "detail": {"code": TASK_DIALOG_CODE, "message": message, "data": {"started": False}},
        "structured_content": {},
        "text": f"Refused, nothing started: {message}. Ask the human to finish or cancel the "
        "dialog, then call again.",
    }


def _not_applied_envelope(
    result: FreezeResult, not_applied: list[str], toggled: list[str], frozen: bool
) -> ResultEnvelope:
    """Refuse a toggle the GUI did not apply, naming what did change, since that stays changed."""
    verb, state = ("froze", "frozen") if frozen else ("unfroze", "unfrozen")
    applied = f"{verb} {', '.join(toggled)} but " if toggled else "ran but "
    message = (
        f"{TOGGLE_COMMAND} {applied}left {', '.join(not_applied)} not {state}: the GUI did not "
        "select them, which happens while a task dialog restricts the selection"
    )
    return {
        "schema": "fcb.result-envelope/1",
        "status": "SPEC_FAILED",
        "detail": {
            "code": NOT_APPLIED_CODE,
            "message": message,
            "objects": not_applied,
            "toggled": toggled,
        },
        "structured_content": result,
        "text": f"{message}. Close the task dialog in FreeCAD and call again.",
    }
