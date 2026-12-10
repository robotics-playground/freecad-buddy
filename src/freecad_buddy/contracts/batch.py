"""``document_batch`` wire types (AD-36): one AD-5 mutation carrying several typed steps.

Stdlib only.
"""

from __future__ import annotations

from typing import TypedDict

from freecad_buddy.contracts.mutation import MutationBlock


class BatchStepResult(TypedDict):
    tool: str  # the step's tool
    result: dict  # that tool's result payload without its mutation block


class BatchResult(TypedDict, total=False):
    doc: str  # required
    steps: list[BatchStepResult]  # one entry per step, in order; empty on a failed batch
    # 0-based index of the failing step; None when the batch passed or only its final
    # post-verify failed.
    failed_step: int | None
    # The state each object the steps built has after the final recompute, by object Name: a
    # feature_state or a sketch_state. Present only on a passed batch that recomputed.
    states: dict[str, dict]
    mutation: MutationBlock  # required; the one block for the whole batch
