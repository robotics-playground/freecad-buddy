"""Per-phase wall-clock timing of the mutation bracket, recorded only inside a collector (AD-24).

The bridge overhead budget (validation-harness-design §3.3) splits one mutation into the phases
the bridge adds around FreeCAD's own work:

``gate_fingerprint``
    the gate's pre-mutation fingerprint (``confirm.gate_mutation``).
``snapshot``
    the reference snapshot and the ``saveCopy`` file snapshot taken before the transaction.
``post_verify``
    the references the op wrote, the op's recompute check and ``post_verify``.
``fingerprint_after``
    the fingerprint of the committed document.

``recompute`` is FreeCAD's ``document.recompute()`` after the op. It is recorded beside the four
phases and never counts against the budget, and neither does the op body, which is not timed.

``phase`` records only while ``collect`` is active in the calling context; otherwise it records
nothing and returns nothing, so the result envelope and the audit lines stay as they are.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_SINK: ContextVar[dict[str, float] | None] = ContextVar("fcb_phase_clock_sink", default=None)


@contextmanager
def collect() -> Iterator[dict[str, float]]:
    """Collect the phase durations, in milliseconds, of the calls made inside the block.

    A phase entered more than once adds its durations under one key.
    """
    sink: dict[str, float] = {}
    token = _SINK.set(sink)
    try:
        yield sink
    finally:
        _SINK.reset(token)


@contextmanager
def phase(name: str) -> Iterator[None]:
    """Time the block as phase ``name`` when a collector is active; otherwise do nothing."""
    sink = _SINK.get()
    if sink is None:
        yield
        return
    start = time.perf_counter()
    try:
        yield
    finally:
        sink[name] = sink.get(name, 0.0) + (time.perf_counter() - start) * 1000.0
