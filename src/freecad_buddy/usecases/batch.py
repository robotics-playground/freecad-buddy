"""``document_batch``: ordered typed mutation steps as one AD-5 mutation (AD-36).

The batch takes one gate, one snapshot, one transaction, one post-verify and one fingerprint pair
for all its steps. Each step is a typed tool run in step mode (``step_mode``): its op edits the
batch document inside the batch's transaction and the batch alone recomputes. The batch recomputes
before a step whose tool reads geometry (``unverified.reads_geometry``) when an earlier step
changed the document, and once at the end unless batch ``recompute`` is ``False``. Any step that
raises aborts and rolls back the whole batch.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Mapping

from freecad_buddy.contracts import ResultEnvelope
from freecad_buddy.usecases import confirm as confirm_gate
from freecad_buddy.usecases import shim, step_mode, tnp_guard, transaction, unverified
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
            objects = step["params"].get("objects")
            for name in objects if isinstance(objects, list) else []:
                if isinstance(name, str):
                    freed.add(name)
                    seen.pop(name, None)
    return None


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
    :param recompute: ``False`` skips the final recompute and post-verify; the touched objects
        join the unverified set. A step that reads geometry still gets its recompute first.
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

        checked: set[int] = set()

        def check(checked_document: object, applied: int) -> None:
            """Run the checks due at the recompute that just ran; the first failure names its step.

            A check runs at the first recompute after its step, where it reads the state its own
            step produced. A repeatable check (``step_mode.repeatable``) runs again at every later
            recompute, so a later step that changes what the checked shape is built from, without
            reading geometry itself, cannot hide the break. A check that pins a value its step
            wrote runs once: a later step may rewrite that value on purpose.
            """
            for index, owners, recompute_check in run.recompute_checks:
                if index > applied or _deleted_later(run, index, owners):
                    continue
                if index in checked and not step_mode.is_repeatable(recompute_check):
                    continue
                repeat = index in checked
                checked.add(index)
                try:
                    if repeat:
                        recompute_check(checked_document, repeat=True)
                    else:
                        recompute_check(checked_document)
                except Exception as exc:
                    if not isinstance(exc, transaction.RecomputeFailure) and any(
                        run.deleted_at.get(owner, -1) > index for owner in owners
                    ):
                        # An object a later step deleted: the check has nothing to read.
                        continue
                    failed_step.append(index)
                    # A check that passed at an earlier recompute broke since the last one.
                    run.suspects = (run.since if repeat else index, applied)
                    raise

        def op(batch_document: object) -> list[str]:
            stale = False
            broken_before = {name for name, _ in unverified.invalid_objects(batch_document)}
            # A deferred batch has no final audit, so one that recomputes between steps audits
            # the references itself at the end.
            refs_before = (
                tnp_guard.snapshot_references(batch_document)
                if not recompute and any(unverified.reads_geometry(s["tool"]) for s in steps[1:])
                else None
            )
            for index, step in enumerate(steps):
                tool = step["tool"]
                if stale and unverified.reads_geometry(tool):
                    try:
                        batch_document.recompute()
                    except Exception as exc:
                        failed_step.append(index - 1)
                        run.suspects = (run.since, index - 1)
                        raise transaction.RecomputeFailure(
                            RECOMPUTE_ERROR_CODE,
                            f"the recompute after step {index - 1} raised {type(exc).__name__}: "
                            f"{exc}; the cause is one of steps {run.since}..{index - 1}",
                        ) from exc
                    stale = False
                    _refuse_broken_recompute(
                        batch_document, broken_before, run, index - 1, failed_step
                    )
                    if recompute:
                        check(batch_document, index - 1)
                    run.baseline = tnp_guard.snapshot_references(batch_document)
                    run.written_references = tnp_guard.rebase_renumbered(
                        run.written_references, run.baseline
                    )
                    run.since = index
                run.index = index
                try:
                    with step_mode.running(run):
                        envelope = op_table[tool](
                            held, doc=handle, recompute=False, **step["params"]
                        )
                    if envelope["status"] != "OK":
                        raise ValidationError(envelope.get("text") or envelope["status"])
                except Exception as exc:
                    failed_step.append(index)
                    if isinstance(exc, ValidationError) and not run.in_op:
                        run.refusal = exc
                    raise
                result = dict(envelope["structured_content"])
                result.pop("mutation", None)
                results.append({"tool": tool, "result": result})
                stale = True
            run.applied_all = True
            if refs_before is not None:
                _refuse_flagged_references(
                    batch_document, refs_before + run.created_references, run, broken_before
                )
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
            # Filled by the steps' prechecks while the bracket runs; the audit reads it afterwards.
            deleted=run.deleted,
            recompute_check=lambda final_document: check(final_document, len(steps) - 1),
            removed_bindings=run.removed_bindings,
            recompute=recompute,
            written_references=lambda: run.written_references,
            created_references=lambda: run.created_references,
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

    The object is gone, so its check has nothing to read. An object an earlier step deleted and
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
        # The final recompute or check failed: the last step ran before it. A recompute failure
        # was caused by a step since the previous recompute; a validity or constraint failure
        # (the recompute was clean) can come from any step.
        index = len(steps) - 1
        suspects = (run.since if not block["post_verify"]["recompute_clean"] else 0, index)
    content["failed_step"] = index
    if passed:
        _read_results_again(document, results, run, recompute)
        content["undo_steps"] = 1 if _heads_undo(document, label) else 0
        if recompute:
            content["states"] = _final_states(document, run)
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


def _refuse_broken_recompute(
    document: object,
    broken_before: set[str],
    run: step_mode.StepRun,
    last_applied: int,
    failed_step: list[int],
) -> None:
    """Fail the batch when a recompute between steps left an object broken that was sound before.

    The broken object belongs to a step already applied, so the failure names the last applied
    step and the range since the previous recompute, not the step about to read the shape.
    """
    broken = [name for name, _ in unverified.invalid_objects(document) if name not in broken_before]
    if not broken:
        return
    run.suspects = (run.since, last_applied)
    failed_step.append(last_applied)
    raise transaction.RecomputeFailure(
        RECOMPUTE_ERROR_CODE,
        f"the recompute after step {last_applied} left {len(broken)} object(s) invalid: "
        f"{', '.join(broken[:20])}; the cause is one of steps {run.since}..{last_applied}",
    )


class TnpAuditFlagged(Exception):
    """A deferred batch's recompute between steps changed a reference no step wrote."""

    def __init__(self, message: str, tnp_audit: dict) -> None:
        super().__init__(message)
        self.tnp_audit = tnp_audit


def _refuse_flagged_references(
    document: object, refs_before: list, run: step_mode.StepRun, broken_before: set[str]
) -> None:
    """Fail the batch when the references differ from before in a way no step wrote.

    The batch recomputed between steps, so FreeCAD may have rewritten a reference of an object
    no step touched. An object already invalid before the batch does not count.
    """
    audit = tnp_guard.audit_references(
        document,
        refs_before,
        run.written_references,
        frozenset(run.deleted),
        removed_bindings=run.removed_bindings,
    )
    if audit["status"] != "FLAGGED":
        return
    failing = [
        finding
        for finding in audit["findings"]
        if finding["verdict"] not in ("PASS", "RE_BASELINED")
        and finding["owner"] not in broken_before
    ]
    if failing:
        raise TnpAuditFlagged(
            "TNP audit flagged {} reference(s): {}".format(
                len(failing),
                "; ".join(f"{f['owner']}.{f['prop']} {f['verdict']}" for f in failing),
            ),
            audit,
        )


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


def _final_states(document: object, run: step_mode.StepRun) -> dict:
    """One read of each reported object that still exists after the final recompute."""
    return {
        name: reader(document)
        for name, reader in run.state_readers.items()
        if document.getObject(name) is not None
    }
