"""``document_batch`` wire types (AD-36): one AD-5 mutation carrying several typed steps.

Stdlib only.
"""

from __future__ import annotations

from typing import NotRequired, TypedDict

from freecad_buddy.contracts.mutation import MutationBlock, PostVerifyBlock


class BatchStepResult(TypedDict):
    tool: str  # the step's tool
    # That tool's result payload without its mutation block. A `feature_state` or `sketch_state`
    # in it is the object's FINAL state after the batch (as in `states`), not its state after
    # this step; a deferred batch leaves the unreadable placeholder.
    result: dict
    # The step's own post-verify, run right after the step's recompute. Present only when the
    # batch recomputes and the step changed the document; a deferred batch checks no step.
    post_verify: NotRequired[PostVerifyBlock]


class BatchResult(TypedDict, total=False):
    doc: str  # required
    steps: list[BatchStepResult]  # one entry per step, in order; empty on a failed batch
    # 0-based index of the failing step; None when the batch passed. A batch that recomputes
    # names the step whose own post-verify failed. The result checks of sweeps, lofts and
    # booleans run again after the last step: a failure there names the step that built the
    # result, and `detail.data.suspect_steps` holds `[that step, last]`. A deferred batch fails
    # only where it closes the earlier steps before a step that reads geometry: it names the
    # last of them, and `suspect_steps` holds the `[first, last]` steps since the previous close.
    failed_step: int | None
    # The state each object the steps built has after the final recompute, by object Name: a
    # feature_state or a sketch_state. Present only on a passed batch that recomputed.
    states: dict[str, dict]
    # 1 when the batch committed one undo step, else 0. A step's own `undo_steps` reads 0.
    undo_steps: int
    # required; the one block for the whole batch. Its `post_verify` is the block of the last
    # step that ran; every step's own block is in `steps`.
    mutation: MutationBlock
