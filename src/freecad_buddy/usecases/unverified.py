"""The unverified set's close, and the reads-geometry declaration (AD-5).

A ``recompute: false`` edit commits without a check and joins the document's unverified set
(``DocumentRegistry``). Before any later path that recomputes, ``close_unverified`` rebuilds the
set's objects and runs the full post-verify over them in a transaction of its own, so the next
recomputing mutation never rebuilds them inside its own bracket and its rollback proof stays
sound.
"""

from __future__ import annotations

from freecad_buddy.contracts import ResultEnvelope
from freecad_buddy.usecases import shim, tnp_guard, transaction
from freecad_buddy.usecases.transaction import _invalid_objects as invalid_objects
from freecad_buddy.usecases.documents import DocumentRegistry, ValidationError, touched_objects

CLOSE_TRANSACTION_NAME = "close unverified"
CLOSE_FAILED_CODE = "unverified.close_failed"
# ``detail.objects`` names at most this many objects; ``detail.data.objects`` lists them all.
_LISTED_OBJECTS = 20

# Whether a typed mutating tool reads the geometry of an object other than the one it creates, in
# any of its parameter forms: a face or edge selector, a shape reference, an up-to reference, a
# profile or section, external geometry, a dress-up base. A flagged tool run with
# ``recompute: false`` closes the unverified set first, so its op never reads a stale shape. A
# tool whose every form writes only what it names is False. One declaration per typed mutating
# tool: ``reads_geometry`` raises for an undeclared one, so a new tool cannot skip the decision.
READS_GEOMETRY: dict[str, bool] = {
    "sketch_create": True,  # `face` attaches to a face of an existing shape
    "sketch_add_geometry": False,
    "sketch_add_constraint": False,
    "sketch_add_external_geometry": True,  # projects an edge of another object
    "sketch_remove_geometry": False,
    "sketch_remove_constraint": False,
    "sketch_set_datum": False,
    "sketch_toggle_construction": False,
    "feature_body_create": True,  # base_feature reads the shape of the object it adopts
    "feature_datum": True,  # a plane or line can attach to a face or edge
    "feature_parameters_define": False,
    "feature_pad": True,  # `up_to_face` reads a face
    "feature_pocket": True,  # `up_to_face` reads a face
    "feature_revolve": True,  # `axis` can name an edge
    "feature_loft": True,  # sections are profiles whose shapes the loft reads
    "feature_sweep": True,  # the spine is an edge path
    "feature_hole": True,  # the position sketch lies on a face
    "feature_fillet": True,  # edges of the base shape
    "feature_chamfer": True,  # edges of the base shape
    "feature_pattern": True,  # a direction or axis can name an edge
    "feature_mirror": True,  # a plane can name a face
    "feature_set_parameters": True,  # AttachmentOffset and MapReversed re-read the support shape
    "feature_set_expression": True,  # the precheck evaluates the text, which can read a Shape value
    "feature_part_primitive": False,
    "feature_part_boolean": True,  # booleans read the shapes of their inputs
    "document_object_delete": False,  # removes objects by name; no shape is read
}


def reads_geometry(tool: str) -> bool:
    """Whether ``tool`` reads existing geometry; raises ``KeyError`` for an undeclared tool."""
    return READS_GEOMETRY[tool]


def needs_close(tool: str, recompute: bool) -> bool:
    """Whether the unverified set must close before ``tool`` runs with ``recompute``."""
    return recompute or reads_geometry(tool)


def close_unverified(
    registry: DocumentRegistry, handle: str, document: object
) -> ResultEnvelope | None:
    """Close the unverified set of ``document``; ``None`` on a pass, else the refusal envelope.

    Runs with the registry lock held. The close takes no snapshot and proves no rollback: it
    commits its own ``close unverified`` transaction whether the checks pass or fail, and a
    failure leaves the members in the set. Frozen members stay in the set and are skipped, since
    FreeCAD never rebuilds them.
    """
    members = [name for name in registry.unverified(handle) if not _is_frozen(document, name)]
    if not members:
        return None
    document.openTransaction(CLOSE_TRANSACTION_NAME)
    try:
        report, pending = check_members(document, handle, members)
    finally:
        document.commitTransaction()
        shim.close_pending_transaction(CLOSE_TRANSACTION_NAME)
    if report["passed"]:
        registry.clear_unverified(handle, members)
        return None
    return _refusal(document, members, report["explanation"], pending)


def check_members(
    document: object, handle: str, members: list[str]
) -> tuple[dict, list[str]]:
    """Recompute ``document`` and run the post-verify over ``members``.

    Returns ``(report, pending)``: ``report["passed"]`` is false when a check failed or the
    recompute rebuilt nothing (an unfrozen member still holds ``Touched``: the document may skip
    recomputes, or a recompute was aborted); ``pending`` lists those members. A failed
    ``post_verify`` returns its own block, which carries ``recompute_clean``.
    """
    pending: list[str] = []
    try:
        refs_before = tnp_guard.snapshot_references(document)
        document.recompute()
        report = transaction.post_verify(document, handle, members, refs_before)
        pending = _still_touched(document, members)
        if report["passed"] and pending:
            report = {
                "passed": False,
                "explanation": "recompute left "
                f"{len(pending)} object(s) Touched: {', '.join(pending)}; the document may "
                "skip recomputes (RecomputesFrozen) or a recompute was aborted",
            }
    except Exception as exc:  # noqa: BLE001 - a failed check is a failed close, never a raw error
        report = {"passed": False, "explanation": f"{type(exc).__name__}: {exc}"}
    return report, pending


def unfrozen_members(document: object, members: list[str]) -> list[str]:
    """The ``members`` that still exist in ``document`` and that FreeCAD rebuilds."""
    return [
        name
        for name in members
        if document.getObject(name) is not None and not _is_frozen(document, name)
    ]


def _still_touched(document: object, members: list[str]) -> list[str]:
    """The unfrozen members whose ``State`` still holds ``Touched``."""
    pending = []
    for name in members:
        obj = document.getObject(name)
        if obj is not None and "Touched" in list(obj.State) and not shim.is_frozen(obj):
            pending.append(name)
    return pending


def close_before_gate(
    registry: DocumentRegistry,
    handle: str,
    document: object,
    tool: str,
    recompute: bool,
    params: dict,
) -> tuple[ResultEnvelope | None, str | None]:
    """Close the set before a mutation's gate; return ``(refusal, token_digest)``.

    ``token_digest`` is the document's digest before the close, taken only when the call carries
    a confirm and a close will run on a non-empty set: a preview token binds what the previewer
    saw, and the close rebuilds shapes before the gate reads its own fingerprint.

    :raises ValidationError: the call carries a confirm and the pre-close state cannot be read.
    """
    if not (needs_close(tool, recompute) and registry.unverified(handle)):
        return None, None
    token_digest = None
    if params.get("confirm") is not None:
        from freecad_buddy.usecases.fingerprint import fingerprint

        try:
            token_digest = fingerprint(document)["digest"]
        except Exception as exc:  # noqa: BLE001 - any unreadable state is a refusal
            raise ValidationError(
                f"cannot read the state of {handle} before the close to check confirm: {exc}"
            ) from exc
    return close_unverified(registry, handle, document), token_digest


def _is_frozen(document: object, name: str) -> bool:
    obj = document.getObject(name)
    return obj is not None and shim.is_frozen(obj)


def _refusal(
    document: object, members: list[str], explanation: str | None, pending: list[str]
) -> ResultEnvelope:
    """The ``unverified.close_failed`` refusal: the requested call never started."""
    failing = [{"name": name, "status": status} for name, status in invalid_objects(document)]
    failing += [
        {"name": name, "status": "Touched"}
        for name in pending
        if name not in {entry["name"] for entry in failing}
    ]
    objects = failing or [{"name": name, "status": explanation or ""} for name in members]
    names = [entry["name"] for entry in objects][:_LISTED_OBJECTS]
    message = f"the close of the unverified set ran and failed: {explanation}"
    return {
        "schema": "fcb.result-envelope/1",
        "status": "RECOMPUTE_ERROR",
        "detail": {
            "code": CLOSE_FAILED_CODE,
            "message": message,
            "objects": names,
            "data": {"started": False, "objects": objects},
        },
        "structured_content": {
            "unverified": sorted(members),
            "frozen": shim.frozen_objects(document),
        },
        "text": f"Refused, nothing started: {message}. Fix the failing objects, or undo the "
        "edits that broke them with document_undo (newest edit first).",
    }


def record_result(
    registry: DocumentRegistry,
    handle: str,
    document: object,
    envelope: ResultEnvelope,
    recompute: bool,
) -> None:
    """Add the edit's objects to the set when it committed deferred, and report the set.

    ``document`` is the one ``run_mutation`` returned, which is a reopened object after a
    snapshot restore. The lists are written into the result's ``mutation`` block.
    """
    content = envelope.get("structured_content")
    block = content.get("mutation") if isinstance(content, dict) else None
    if block is None:
        return
    if not recompute and not block["rolled_back"]:
        registry.mark_unverified(handle, block.get("touched") or [], document)
    elif not recompute:
        # The abort restored objects without a recompute, so an object that was Touched stays
        # Touched; the next bracket would rebuild it inside its own transaction.
        registry.mark_unverified(handle, touched_objects(document), document)
    block["unverified"] = registry.unverified(handle, document)
    block["frozen"] = shim.frozen_objects(document)
