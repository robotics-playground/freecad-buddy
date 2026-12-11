"""Step mode: a typed mutation tool run as one step of a batch (AD-36).

A typed tool builds its ``precheck`` and ``op``, then hands them to ``_feature_mutation`` or
``_sketch_mutation``, which wrap them in the mutation bracket. While a batch runs a step, a
``StepRun`` is active and those two functions call ``apply_step`` instead: the op runs on the
batch's document inside the batch's own transaction, and the tool's own post-processing of its
result (ids collected by the op, ``report``) runs as usual. The batch owns the gate, the snapshot,
the recompute and the post-verify.

Kept apart from ``batch`` so ``features`` and ``sketches`` can import it without a cycle.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

from freecad_buddy.contracts import ResultEnvelope
from freecad_buddy.usecases import tnp_guard
from freecad_buddy.usecases.documents import ValidationError


@dataclass
class StepRun:
    """What the steps of one batch share: the document they edit and what the bracket needs back."""

    handle: str
    document: object
    index: int = 0
    # The first step applied since the last recompute: steps from it on may have caused a failure.
    since: int = 0
    suspects: tuple[int, int] | None = None
    # True once every step has been applied: only then does a failure belong to a step.
    applied_all: bool = False
    touched: list[str] = field(default_factory=list)
    # The refusal a step raised before its op; it names the batch failure's status and code.
    refusal: ValidationError | None = None
    # Filled by each step's precheck and op, read by the bracket after the ops ran.
    deleted: set[str] = field(default_factory=set)
    removed_bindings: list[tuple[str, str]] = field(default_factory=list)
    # The references the steps wrote, each read right after its step and before any recompute.
    written_references: list[tnp_guard.RefRecord] = field(default_factory=list)
    # The references of the whole document right after a recompute between steps; the next step's
    # written references are the ones that differ from it, so a rewrite FreeCAD made at that
    # recompute does not read as the step's own write.
    baseline: list[tnp_guard.RefRecord] | None = None
    # The references of each object a step created, as the step left them: the audit's baseline
    # for objects that were not in the document before the batch.
    created_references: list[tnp_guard.RefRecord] = field(default_factory=list)
    # ``(step index, owners, check)``: runs at the first recompute after its step, and at later
    # ones when the check is repeatable.
    recompute_checks: list[tuple[int, list[str], Callable[[object], None]]] = field(
        default_factory=list
    )
    # The objects each step reports on, by step index: its own object, else everything it touched.
    owners: dict[int, list[str]] = field(default_factory=dict)
    # Object Name -> index of the step that deleted it.
    deleted_at: dict[str, int] = field(default_factory=dict)
    # The Names each step touched, by step index.
    touched_by_step: dict[int, list[str]] = field(default_factory=dict)
    # ``{object name: reader}``: reads the state of an object a step reported; a later step wins.
    state_readers: dict[str, Callable[[object], dict]] = field(default_factory=dict)
    # Step index -> the tool's ``report``; the batch reads it again after the final recompute.
    reports: dict[int, Callable[[object], dict]] = field(default_factory=dict)
    # True while a step's op runs: a refusal raised before it is the step's own, one raised
    # inside it is a failure of the mutation, as in a single call.
    in_op: bool = False


_ACTIVE: ContextVar[StepRun | None] = ContextVar("fcb_batch_step", default=None)


def repeatable(check: Callable[[object], None]) -> Callable[[object], None]:
    """Mark a recompute check that reads only the shape its own step built.

    Such a check holds at every later recompute unless something broke the object, so the batch
    runs it again after later steps, as ``check(document, repeat=True)``; the repeat may skip a
    costly part the first run covered. A check that pins a value its step wrote does not qualify:
    a later step may rewrite that value on purpose.
    """
    check.repeatable = True
    return check


def is_repeatable(check: Callable[[object], None]) -> bool:
    """Whether ``check`` was marked by ``repeatable``."""
    return getattr(check, "repeatable", False)


def active() -> StepRun | None:
    """The batch step being run on this thread, or ``None`` outside a batch."""
    return _ACTIVE.get()


@contextmanager
def running(run: StepRun) -> Iterator[None]:
    """Make ``run`` the active step run for the body of the ``with``."""
    token = _ACTIVE.set(run)
    try:
        yield
    finally:
        _ACTIVE.reset(token)


def apply_step(
    run: StepRun,
    op: Callable[[object], list[str]],
    precheck: Callable[[object], None] | None,
    deleted: Collection[str] | None,
    removed_bindings: Collection[tuple[str, str]],
    recompute_check: Callable[[object], None] | None,
    state_name: str | None,
    state_reader: Callable[[object], dict],
    report: Callable[[object], dict] | None = None,
) -> list[str]:
    """Run one step's precheck and op on the batch document; return the names the op touched.

    The precheck runs here, inside the batch's transaction, because a later step's precheck reads
    objects an earlier step created. A refusal raised by either rolls back the whole batch.

    :param state_name: the object whose final state the batch reports; ``None`` reports none.
    :param report: the tool's result fields; the batch reads them again after the final recompute,
        since a value read inside the transaction predates it.
    """
    if precheck is not None:
        precheck(run.document)
    run.deleted.update(deleted or ())
    for name in deleted or ():
        run.deleted_at[name] = run.index
        run.state_readers.pop(name, None)
    existing = {obj.Name for obj in run.document.Objects}
    run.in_op = True
    try:
        touched = list(op(run.document) or [])
    finally:
        run.in_op = False
    run.touched.extend(name for name in touched if name not in run.touched)
    run.touched_by_step[run.index] = touched
    # Only the touched objects, and of those only what differs from the state the step started
    # from: FreeCAD may have rewritten a reference at a recompute between steps.
    reading = tnp_guard.snapshot_references(run.document, touched)
    created = {name for name in touched if name not in existing}
    run.created_references.extend(r for r in reading if r["owner"] in created)
    run.written_references = tnp_guard.record_step_writes(
        run.written_references, reading, touched, run.baseline
    )
    run.baseline = None
    run.removed_bindings.extend(removed_bindings)
    run.owners[run.index] = [state_name] if state_name else list(touched)
    if recompute_check is not None:
        run.recompute_checks.append((run.index, run.owners[run.index], recompute_check))
    if report is not None:
        run.reports[run.index] = report
    if state_name:
        # The first reader stays: a sketch edited again by a feature tool is still a sketch.
        run.state_readers.setdefault(state_name, state_reader)
    return touched


def step_envelope(content: dict) -> ResultEnvelope:
    """The ``OK`` envelope a step hands back to its tool; it has no ``mutation`` block."""
    return {
        "schema": "fcb.result-envelope/1",
        "status": "OK",
        "detail": None,
        "structured_content": content,
        "text": "",
    }


class HeldRegistry:
    """The registry a step sees: it resolves only the batch's document, without the lock.

    The batch already holds the registry lock, which is not re-entrant, so a tool that reads the
    document through ``with_document`` before its bracket would deadlock on the real registry.
    """

    def __init__(self, run: StepRun) -> None:
        self._run = run

    def with_document(self, doc: str | None, fn: Callable[[str, object], object]) -> object:
        """Run ``fn(handle, document)`` on the batch document; any other handle is refused."""
        if doc not in (None, self._run.handle):
            raise ValidationError(f"a batch step can only address the batch document, not {doc}")
        return fn(self._run.handle, self._run.document)
