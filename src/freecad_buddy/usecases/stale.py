"""Stale-shape warnings for tools that measure or write geometry (AD-5, AD-38).

An object in the document's unverified set was edited with ``recompute: false`` and not rebuilt
yet. A frozen object is never rebuilt. In both cases its stored shape can differ from what its
inputs now describe, so a measurement or an export of it, or of anything that depends on it,
can be out of date. The warning names each such object. It never changes the status, the
verdict or a check's ``passed``.
"""

from __future__ import annotations

from collections.abc import Iterable

from freecad_buddy.contracts import ResultEnvelope, with_stale_text
from freecad_buddy.usecases import shim
from freecad_buddy.usecases.documents import DocumentRegistry

UNVERIFIED_ID = "stale.unverified"
FROZEN_ID = "stale.frozen"

_REASONS = {
    UNVERIFIED_ID: "was edited with recompute false and no close has verified it",
    FROZEN_ID: "is frozen and FreeCAD never rebuilds it",
}


def stale_warnings(
    registry: DocumentRegistry,
    handle: str,
    document: object,
    objects: Iterable[object],
    closure: bool = True,
) -> list[dict]:
    """One ``stale.unverified`` or ``stale.frozen`` check per stale object in scope.

    The scope is ``objects`` plus every object in their ``OutListRecursive``; ``closure=False``
    keeps ``objects`` alone, for a caller whose ``objects`` already hold the whole document.
    Runs with the registry lock held. Ordered by object ``Name``; an object that is both
    unverified and frozen gets both checks. ``[]`` when nothing in scope is stale.
    """
    in_scope: dict[str, object] = {}
    for obj in objects:
        if obj is None:
            continue
        in_scope[obj.Name] = obj
        if closure:
            for dependency in _dependencies(obj, document):
                in_scope[dependency.Name] = dependency
    unverified = set(registry.unverified(handle, document))
    checks = []
    for name in sorted(in_scope):
        if name in unverified:
            checks.append(_warning(UNVERIFIED_ID, name))
        if shim.is_frozen(in_scope[name]):
            checks.append(_warning(FROZEN_ID, name))
    return checks


def _dependencies(obj: object, document: object) -> list[object]:
    """The objects ``obj`` depends on in ``document``; none when FreeCAD cannot walk the graph.

    A cyclic graph raises ``Base::BadGraphError``; a warning never fails the measurement it
    decorates. A link into another document is skipped: that document keeps its own set, and its
    object Names are not this document's.
    """
    try:
        dependencies = list(getattr(obj, "OutListRecursive", None) or [])
    except Exception:  # noqa: BLE001 - FreeCAD raises its own exception types for a bad graph
        return []
    return [dep for dep in dependencies if getattr(dep, "Document", document) is document]


def attach_stale_warnings(
    envelope: ResultEnvelope,
    registry: DocumentRegistry,
    handle: str,
    document: object,
    objects: Iterable[object],
    closure: bool = True,
) -> ResultEnvelope:
    """Add the stale warnings for ``objects`` to ``envelope`` in place, and return it.

    The warnings go to ``structured_content["warnings"]`` and the text names the objects. An
    envelope without a structured result (a refusal) is left as it is, and so is the result of a
    registry that sets ``reports_stale`` to ``False`` (the bracket's own checks).
    """
    if not getattr(registry, "reports_stale", True):
        return envelope
    return add_warnings(envelope, stale_warnings(registry, handle, document, objects, closure))


def add_warnings(envelope: ResultEnvelope, warnings: list[dict]) -> ResultEnvelope:
    """Append ``warnings`` to ``envelope`` in place and name their objects in the text."""
    structured = envelope.get("structured_content")
    if warnings and isinstance(structured, dict) and structured:
        structured["warnings"] = [*structured.get("warnings", []), *warnings]
        envelope["text"] = with_stale_text(envelope["text"], warnings)
    return envelope


def objects_named(document: object, names: Iterable[str | None]) -> list[object]:
    """The objects of ``document`` called ``names``; a missing or ``None`` name is skipped."""
    found = (document.getObject(name) for name in names if name)
    return [obj for obj in found if obj is not None]


def _warning(check_id: str, name: str) -> dict:
    return {
        "id": check_id,
        "passed": False,
        "detail": {"message": f"{name} {_REASONS[check_id]}", "objects": [name]},
    }
