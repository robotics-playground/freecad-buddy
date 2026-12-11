"""``document_batch``: ordered typed mutation steps as one AD-5 mutation (AD-36).

The batch takes one gate, one snapshot, one transaction and one fingerprint pair for all its
steps. Each step is a typed tool run in step mode (``step_mode``): its op edits the batch document
inside the batch's transaction. With ``recompute`` true the batch then recomputes and runs that
step's full post-verify, as a single call does, so the first step that fails is the failed step.
With ``recompute`` false it does what a chain of deferred calls does: no check per step, a close
of the earlier steps before a step whose tool reads geometry, and the touched objects join the
unverified set. Any step that raises aborts and rolls back the whole batch.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Mapping

from freecad_buddy.contracts import ResultEnvelope
from freecad_buddy.usecases import confirm as confirm_gate
from freecad_buddy.usecases import (
    result_projection,
    shim,
    step_mode,
    tnp_guard,
    transaction,
    unverified,
)
from freecad_buddy.usecases.documents import DocumentRegistry, ValidationError
from freecad_buddy.usecases import features
from freecad_buddy.usecases.features import _object_state as object_state

TOOL = "document_batch"
INVALID_STEP_CODE = "batch.invalid_step"
NAME_COLLISION_CODE = "batch.name_collision"
# Fields that belong to the batch, not to a step (AD-36).
BATCH_LEVEL_FIELDS = frozenset({"doc", "confirm", "recompute"})
_TOOLS_SUFFIX = "_tools"
# Makes each batch transaction name unique, so the undo list can tell whether this call added one.
_BATCH_CALLS = itertools.count(1)
# The most steps one batch may carry. The run budget adds 120 s per typed step, so 50 steps hold
# the FreeCAD main thread for up to 100 minutes before TIMEOUT; no agent plan needs more edits
# in one transaction, and a longer chain is two batches.
MAX_STEPS = 50
RECOMPUTE_ERROR_CODE = "mutation.recompute_error"


def _own_name(params: dict) -> list[str]:
    name = params.get("name")
    return [name] if isinstance(name, str) and name else []


def _boolean_names(params: dict) -> list[str]:
    """A boolean names its result and, for a cut by several tools, also ``<name>_tools``."""
    names = _own_name(params)
    tools = params.get("tools")
    if names and params.get("operation") == "cut" and isinstance(tools, list) and len(tools) > 1:
        names.append(f"{names[0]}{_TOOLS_SUFFIX}")
    return names


def _creates_nothing(params: dict) -> list[str]:
    return []


# The object Names each step tool creates, from its params: FreeCAD renames a colliding name
# silently, so a later step would address the wrong object. One entry per step tool; a test pins
# the keys to ``unverified.READS_GEOMETRY``. ``feature_parameters_define`` creates nothing here
# because it names an existing VarSet as readily as a new one.
CREATED_NAMES: dict[str, Callable[[dict], list[str]]] = {
    "sketch_create": _own_name,
    "sketch_add_geometry": _creates_nothing,
    "sketch_add_constraint": _creates_nothing,
    "sketch_add_external_geometry": _creates_nothing,
    "sketch_remove_geometry": _creates_nothing,
    "sketch_remove_constraint": _creates_nothing,
    "sketch_set_datum": _creates_nothing,
    "sketch_toggle_construction": _creates_nothing,
    "feature_body_create": _own_name,
    "feature_datum": _own_name,
    "feature_parameters_define": _creates_nothing,
    "feature_pad": _own_name,
    "feature_pocket": _own_name,
    "feature_revolve": _own_name,
    "feature_loft": _own_name,
    "feature_sweep": _own_name,
    "feature_hole": _own_name,
    "feature_fillet": _own_name,
    "feature_chamfer": _own_name,
    "feature_pattern": _own_name,
    "feature_mirror": _own_name,
    "feature_set_parameters": _creates_nothing,
    "feature_set_expression": _creates_nothing,
    "feature_part_primitive": _own_name,
    "feature_part_boolean": _boolean_names,
    "document_object_delete": _creates_nothing,
}


def step_tools() -> frozenset[str]:
    """The tools a batch may run as steps: every typed mutating tool the catalog declares."""
    return frozenset(unverified.READS_GEOMETRY)


def _refusal(code: str, message: str, step: int | None) -> ResultEnvelope:
    """An ``INVALID_INPUT`` for a batch that never started: no transaction, nothing to undo."""
    data: dict = {"started": False}
    if step is not None:
        data["step"] = step
    return {
        "schema": "fcb.result-envelope/1",
        "status": "INVALID_INPUT",
        "detail": {"code": code, "message": message, "data": data},
        "structured_content": {},
        "text": f"Refused, nothing started: {message}",
    }


def validate_steps(
    steps: object, op_table: Mapping[str, Callable], step_schemas: Mapping[str, dict]
) -> ResultEnvelope | None:
    """Check every step before the batch starts; ``None`` when all pass, else the refusal.

    Only the top level of each step's params is checked against that tool's input schema (known
    keys, required keys): FreeCAD's Python carries no JSON-schema validator, so a nested value of
    the wrong type is refused by the step's own tool inside the batch and rolls the batch back.

    :raises ValidationError: ``steps`` is not a non-empty list.
    """
    if not isinstance(steps, list) or not steps:
        raise ValidationError("document_batch requires a non-empty 'steps' list")
    if len(steps) > MAX_STEPS:
        raise ValidationError(
            f"document_batch takes at most {MAX_STEPS} steps, got {len(steps)}; send two batches"
        )
    allowed = step_tools()
    for index, step in enumerate(steps):
        if not isinstance(step, dict) or set(step) != {"tool", "params"}:
            return _refusal(
                INVALID_STEP_CODE, f"step {index} must be an object with 'tool' and 'params'", index
            )
        tool, params = step["tool"], step["params"]
        if not isinstance(tool, str) or tool not in allowed or tool not in op_table:
            return _refusal(
                INVALID_STEP_CODE,
                f"step {index}: {tool!r} is not a tool a batch can run as a step "
                f"(steps: {', '.join(sorted(allowed))})",
                index,
            )
        if not isinstance(params, dict):
            return _refusal(
                INVALID_STEP_CODE, f"step {index} ({tool}): 'params' must be an object", index
            )
        carried = sorted(BATCH_LEVEL_FIELDS & set(params))
        if carried:
            return _refusal(
                INVALID_STEP_CODE,
                f"step {index} ({tool}) carries {', '.join(carried)}; those are batch-level fields",
                index,
            )
        schema = step_schemas[tool]
        unknown = sorted(set(params) - set(schema.get("properties", {})))
        if unknown and schema.get("additionalProperties") is False:
            return _refusal(
                INVALID_STEP_CODE,
                f"step {index} ({tool}) has unknown params: {', '.join(unknown)}",
                index,
            )
        missing = [key for key in schema.get("required", []) if key not in params and key != "doc"]
        if missing:
            return _refusal(
                INVALID_STEP_CODE,
                f"step {index} ({tool}) lacks required params: {', '.join(missing)}",
                index,
            )
    return None


def find_name_collision(steps: list[dict], document: object) -> ResultEnvelope | None:
    """Refuse a name a step creates that an earlier step creates or the document already holds."""
    seen: dict[str, int] = {}
    freed: set[str] = set()
    for index, step in enumerate(steps):
        for name in CREATED_NAMES[step["tool"]](step["params"]):
            if name in seen:
                reason = f"step {seen[name]} already creates it"
            elif name not in freed and document.getObject(name) is not None:
                reason = "the document already holds an object with that Name"
            else:
                seen[name] = index
                continue
            return _refusal(
                NAME_COLLISION_CODE,
                f"step {index} ({step['tool']}) creates {name!r}, but {reason}: FreeCAD would "
                "rename it and a later step would address the wrong object",
                index,
            )
        if step["tool"] == "document_object_delete":
            for name in _deleted_names(step["params"], document):
                freed.add(name)
                seen.pop(name, None)
    return None


def _deleted_names(params: dict, document: object) -> list[str]:
    """The Names a delete step frees: the listed objects and, when the document already holds
    them, the members and dependents the delete takes with them (a Body's features, say).

    An object an earlier step creates is not in the document yet, so only the listed Names count.
    """
    listed = [name for name in (params.get("objects") or []) if isinstance(name, str)]
    try:
        plan, _ = features._delete_plan(
            document, listed, with_dependents=bool(params.get("with_dependents"))
        )
    except Exception:  # noqa: BLE001 - the step itself refuses what cannot be planned
        plan = []
    return listed + plan


def batch_closes_set(steps: list[dict], recompute: bool) -> bool:
    """Whether the unverified set closes before the batch (AD-5).

    It does when the batch recomputes or any step reads geometry; an undeclared tool counts as
    reading, so the refusal of an invalid step is never preceded by a skipped close.
    """
    if recompute:
        return True
    return any(
        not isinstance(step, dict)
        or not isinstance(step.get("tool"), str)
        or unverified.READS_GEOMETRY.get(step["tool"], True)
        for step in (steps if isinstance(steps, list) else [])
    )


def _batch_state(recompute: bool) -> Callable[[object], object]:
    """The state the rollback proof reads besides the shapes: every step's tool may change some."""
    if not recompute:
        # The deferred bracket adds the property read itself.
        return object_state
    return lambda document: (object_state(document), shim.properties_snapshot(document))


def document_batch(
    registry: DocumentRegistry,
    op_table: Mapping[str, Callable],
    step_schemas: Mapping[str, dict],
    doc: str | None = None,
    steps: list | None = None,
    recompute: bool = True,
    confirm: dict | None = None,
    audit_sink: object = None,
) -> ResultEnvelope:
    """Run ``steps`` as one mutation on ``doc``; roll the whole batch back when one step fails.

    :param op_table: ``{tool name: use-case function}``; the host builds it from the catalog.
    :param step_schemas: ``{tool name: input schema}`` of the same tools, for the top-level check.
    :param steps: ``[{"tool": str, "params": dict}]``; ``params`` is the tool's input without
        ``doc``, ``confirm`` and ``recompute``.
    :param recompute: ``False`` skips the recompute and post-verify after each step; the touched
        objects join the unverified set. Before a step that reads geometry the batch closes the
        steps applied since its last close.
    :param confirm: the ``preview_id`` of a preview of this batch.
    :raises ValidationError: ``steps`` is not a non-empty list, or the call is not authorized.
    """
    if not isinstance(recompute, bool):
        raise ValidationError("recompute must be a boolean")
    refusal = validate_steps(steps, op_table, step_schemas)
    if refusal is not None:
        return refusal
    params = {"doc": doc, "steps": steps, "confirm": confirm}
    if not recompute:
        params["recompute"] = False
    rebound: list = []

    def call(handle: str, document: object):
        collision = find_name_collision(steps, document)
        if collision is not None:
            return document, collision
        # What the close before the gate clears from the set. A chain of deferred calls clears it
        # at the geometry-reading call, after the earlier edits, so the batch grades it again at
        # its first close.
        cleared = (
            list(registry.unverified(handle))
            if not recompute and batch_closes_set(steps, recompute)
            else []
        )
        token_digest = None
        if batch_closes_set(steps, recompute):
            # The close runs before the gate fingerprint, as for a single recomputing tool.
            refusal, token_digest = unverified.close_before_gate(
                registry, handle, document, TOOL, True, params
            )
            if refusal is not None:
                return document, refusal
        approval, fp_before = confirm_gate.gate_mutation(
            document, handle, TOOL, params, token_digest
        )
        confirm_gate.audit_approval(audit_sink, approval, params)
        rebound.append(document)

        label = f"{TOOL}: {len(steps)} steps {next(_BATCH_CALLS)}"
        run = step_mode.StepRun(handle, document)
        held = step_mode.HeldRegistry(run)
        results: list[dict] = []
        failed_step: list[int] = []

        final_block: list[dict] = []

        def last_block() -> dict:
            """The block of the last verified step; a batch of no-ops has none and checks now."""
            if final_block:
                return final_block[0]
            return transaction.recompute_and_verify(
                run.document, handle, [], tnp_guard.snapshot_references(run.document)
            )

        def op(batch_document: object) -> list[str]:
            # The objects a deferred batch grades at its next close: the ones it touched since
            # the last close, and at first the ones the close before the gate cleared.
            members: list[str] = list(cleared)
            since = 0
            applied = 0
            dirty = False
            # The references of the document as the next step finds it: the batch starts from
            # them and each verified step leaves the reading its audit took, so no step reads
            # the document twice for the state the previous step ended in.
            refs_before = tnp_guard.snapshot_references(batch_document) if recompute else None
            for index, step in enumerate(steps):
                tool = step["tool"]
                if dirty and unverified.reads_geometry(tool):
                    _close_applied_steps(
                        batch_document, handle, members, since, applied, run, failed_step
                    )
                    members = []
                    dirty = False
                run.index = index
                run.last = None
                try:
                    with step_mode.running(run):
                        envelope = op_table[tool](
                            held, doc=handle, recompute=False, **step["params"]
                        )
                    if envelope["status"] != "OK":
                        raise ValidationError(envelope.get("text") or envelope["status"])
                    block = None
                    if recompute and run.last is not None:
                        refs_after: list = []
                        block = _verify_step(
                            batch_document, handle, run.last, refs_before, refs_after
                        )
                        refs_before = refs_after
                except Exception as exc:
                    failed_step.append(index)
                    if isinstance(exc, ValidationError) and not run.in_op:
                        run.refusal = exc
                    raise
                result = dict(envelope["structured_content"])
                result.pop("mutation", None)
                entry = {"tool": tool, "result": result}
                if block is not None:
                    entry["post_verify"] = _wire_block(block)
                    final_block[:] = [block]
                results.append(entry)
                if not recompute and run.last is not None:
                    if not dirty:
                        since = index
                        dirty = True
                    applied = index
                    members.extend(name for name in run.last.touched if name not in members)
            if recompute:
                _recheck_results(batch_document, run, failed_step, len(steps) - 1)
            run.applied_all = True
            return run.touched

        outcome = transaction.run_mutation(
            document,
            handle,
            label,
            op,
            audit_sink=audit_sink,
            tool=TOOL,
            params=params,
            fp_before=fp_before,
            state_probe=_batch_state(recompute),
            recompute=recompute,
            verified_report=last_block if recompute else None,
        )
        rebound.append(outcome[0])
        mutation = (outcome[1].get("structured_content") or {}).get("mutation") or {}
        if run.refusal is None or not (
            mutation.get("rolled_back") and mutation.get("rollback_proven")
        ):
            # A step refused before its op, with the rollback proven, leaves the token usable as
            # a refused single call does; any other outcome may have changed the document.
            confirm_gate.spend_confirm(approval, params)
        unverified.record_result(registry, handle, outcome[0], outcome[1], recompute)
        _shape_result(outcome, handle, results, failed_step, steps, run, recompute, label)
        return outcome

    try:
        _, envelope = registry.with_document(doc, call)
    finally:
        if rebound:
            try:
                registry.rebind(doc, rebound[-1])
            except Exception:  # noqa: BLE001 - a failed rebind must not mask the real outcome
                pass
    return envelope


def _deleted_later(run: step_mode.StepRun, index: int, owners: list[str]) -> bool:
    """Whether a later step deleted every object step ``index`` reports on.

    The object is gone, so its result has nothing to read. An object an earlier step deleted and
    this step created again is not deleted later.
    """
    return bool(owners) and all(run.deleted_at.get(owner, -1) > index for owner in owners)


def _shape_result(
    outcome: tuple[object, ResultEnvelope],
    handle: str,
    results: list[dict],
    failed_step: list[int],
    steps: list[dict],
    run: step_mode.StepRun,
    recompute: bool,
    label: str,
) -> None:
    """Add the batch fields to the envelope ``run_mutation`` returned."""
    document, envelope = outcome
    content = envelope.get("structured_content")
    if not isinstance(content, dict) or "mutation" not in content:
        return
    passed = envelope["status"] == "OK"
    content["doc"] = handle
    content["steps"] = results if passed else []
    block = content["mutation"]
    index = None if passed or not failed_step else failed_step[0]
    suspects = run.suspects
    if index is None and not passed and run.applied_all and block["post_verify"]["passed"] is False:
        # Every step passed its own post-verify, so the commit failed: the last step ran before it.
        index = len(steps) - 1
    content["failed_step"] = index
    if passed:
        _read_results_again(document, results, run, recompute)
        content["undo_steps"] = 1 if _heads_undo(document, label) else 0
        if recompute:
            content["states"] = _final_states(document, run)
            _fill_step_states(results, content["states"])
    if index is not None and not block["touched"]:
        # The bracket never saw the op return: the steps that ran touched these objects.
        block["touched"] = list(run.touched)
    if suspects is not None and index is not None:
        _name_suspects(envelope, suspects)
    refusal = run.refusal
    proven = bool(block.get("rolled_back") and block.get("rollback_proven"))
    if index is not None and refusal is not None and proven:
        # A step's own refusal keeps the status and code it has as a single call; the bracket
        # reports every failure inside it as SPEC_FAILED.
        envelope["status"] = "INVALID_INPUT"
        envelope["detail"] = {
            "code": getattr(refusal, "code", None) or "INVALID_INPUT",
            "message": str(refusal),
            "data": {"step": index},
        }
    if index is not None:
        first, last = suspects if suspects is not None else (index, index)
        cause = (
            f"step {index} ({steps[index]['tool']})"
            if suspects is None
            else f"step {index} ({steps[index]['tool']}); the cause is one of steps {first}..{last}"
        )
        outcome_text = "the whole batch was rolled back" if proven else "the rollback is not proven"
        envelope["text"] = f"{TOOL} failed at {cause}; {outcome_text}. {envelope['text']}"


def _verify_step(
    document: object,
    handle: str,
    step: step_mode.StepOutcome,
    refs_before: list,
    refs_after: list,
) -> dict:
    """Recompute and run the post-verify of one applied step, as a single call does.

    ``refs_after`` receives the references of the verified document, the next step's baseline.

    :raises transaction.StepVerifyFailed: the step's post-verify failed.
    :raises transaction.RecomputeFailure: the step's own recompute check failed.
    """
    block = transaction.recompute_and_verify(
        document,
        handle,
        step.touched,
        refs_before,
        step.deleted,
        step.removed_bindings,
        step.recompute_check,
        refs_after,
    )
    if not block["passed"]:
        raise transaction.StepVerifyFailed(block)
    return block


def _close_applied_steps(
    document: object,
    handle: str,
    members: list[str],
    since: int,
    last_applied: int,
    run: step_mode.StepRun,
    failed_step: list[int],
) -> None:
    """Close the steps applied since the last close, as the close of a chain of deferred calls.

    A deferred batch checks nothing per step, but a step that reads geometry must read built
    shapes. The recompute and the post-verify of the steps since the last close run here; the
    cause of a failure is one of those steps, so the failure names the last one with the range.
    """
    present = unverified.unfrozen_members(document, members)
    run.suspects = (since, last_applied)
    failed_step.append(last_applied)
    report, _ = unverified.check_members(document, handle, present)
    if not report["passed"]:
        if "recompute_clean" in report:
            raise transaction.StepVerifyFailed(report)
        raise transaction.RecomputeFailure(
            RECOMPUTE_ERROR_CODE,
            f"{report['explanation']}; the cause is one of steps {since}..{last_applied}",
        )
    failed_step.pop()
    run.suspects = None


def _recheck_results(
    document: object, run: step_mode.StepRun, failed_step: list[int], last: int
) -> None:
    """Run the result checks of the steps again once every step is applied.

    A later step can degrade a sweep, loft or boolean result without invalidating it, and the
    post-verify of that later step grades only its own objects. A step whose objects a later
    step deleted has nothing to read.
    """
    for index, owners, check in run.result_checks:
        if _deleted_later(run, index, owners):
            continue
        try:
            check(document)
        except Exception:
            failed_step.append(index)
            run.suspects = (index, last)
            raise


def _wire_block(block: dict) -> dict:
    """A step's ``post_verify`` block as the wire carries it: the audit in its wire form."""
    wire = dict(block)
    wire["tnp_audit"] = result_projection.wire_audit(block["tnp_audit"])
    return wire


def _name_suspects(envelope: ResultEnvelope, suspects: tuple[int, int]) -> None:
    """Put the range of steps that may have caused the failure into ``detail.data``."""
    detail = envelope.get("detail")
    if isinstance(detail, dict):
        data = detail.setdefault("data", {})
        data["suspect_steps"] = [suspects[0], suspects[1]]


def _heads_undo(document: object, label: str) -> bool:
    """Whether the batch's own transaction ``label`` heads the document's undo list.

    A batch whose steps changed nothing commits no transaction, and the head is then an earlier
    call's entry; the label is unique per call, so only this batch's own entry matches.
    """
    names = list(document.UndoNames)
    return bool(names) and names[0] == f"buddy: {label}"


def _read_results_again(
    document: object, results: list[dict], run: step_mode.StepRun, recompute: bool
) -> None:
    """Replace what a step read before any recompute.

    A step reads its result inside the transaction. With a final recompute the values that depend
    on it are read again now; without one they are marked not measured. A step records no undo
    step of its own (the batch records one, in the batch result), so each reports 0.
    """
    for index, report in run.reports.items():
        content = results[index]["result"]
        if "undo_steps" in content:
            content["undo_steps"] = 0
        if _deleted_later(run, index, run.owners.get(index, [])):
            continue
        if recompute:
            try:
                content.update(report(document))
            except Exception:  # noqa: BLE001 - the first reading stands when an object is gone
                pass
        else:
            features.mark_values_unmeasured(content)
        if "undo_steps" in content:
            content["undo_steps"] = 0


def _fill_step_states(results: list[dict], states: dict) -> None:
    """Replace the unreadable state a step read inside the transaction with its final one."""
    for entry in results:
        result = entry["result"]
        for state_key, name_key in (("feature_state", "feature"), ("sketch_state", "sketch")):
            if state_key in result and result.get(name_key) in states:
                result[state_key] = states[result[name_key]]


def _final_states(document: object, run: step_mode.StepRun) -> dict:
    """One read of each reported object that still exists after the final recompute."""
    return {
        name: reader(document)
        for name, reader in run.state_readers.items()
        if document.getObject(name) is not None
    }
