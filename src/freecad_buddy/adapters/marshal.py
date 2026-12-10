"""Main-thread marshal.

Separates the queue/blocking logic (here, stdlib-only) from the Qt pump. The headless host
uses ``InlineExecutor`` (no Qt loop, already on the main thread) so use cases go through
``Marshal.call`` regardless of host.

This module imports no Qt at all: the Qt event pump lives in ``hosts/gui_addon/pump.py``,
where Qt is legal without an AD-1 adapters exemption. ``render_probe.py`` is therefore the
single Qt carve-out in this ring.
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Protocol, TypeVar

T = TypeVar("T")


class Executor(Protocol):
    """Schedules a callable on the FreeCAD execution thread. Thread-safe."""

    def submit(self, fn: Callable[[], None]) -> None: ...


class InlineExecutor:
    """Executor that runs the callable inline on the current thread."""

    def submit(self, fn: Callable[[], None]) -> None:
        fn()


class ThreadExecutor:
    """Executor that runs each submitted callable on its own daemon thread.

    A per-submission thread, never a pool: a pooled worker left wedged by an abandoned body
    would silently starve every later call. Threads cannot be killed, so a callable that
    overruns its budget keeps running after ``Marshal.call`` has already raised — the caller
    must treat such a timeout as document-suspect and refuse to blind-retry a mutation.

    This runs the callable off the main thread, which is why the inline host uses it for the
    operator exec path alone; all other FreeCAD state must be touched on the main thread. Hosts
    that already marshal onto a Qt main thread bound that path through their own pump instead.
    """

    def submit(self, fn: Callable[[], None]) -> None:
        threading.Thread(target=fn, daemon=True).start()


class MarshalTimeout(Exception):
    """Raised when a marshaled call does not complete within its budget.

    The wrapped callable may still execute later, so the session is document-suspect until a
    read confirms the document still responds; do not blind-retry a mutation after this. That
    read is refused with ``MarshalBusy`` until the abandoned call finishes.
    """


class MarshalBusy(Exception):
    """Raised when a call is refused because an earlier, timed-out call still runs.

    The refused callable was never submitted, so it is safe to send again once the earlier call
    ends. Submitting it would post a second event to the main thread; FreeCAD pumps Qt events
    inside long operations such as ``openDocument``, which would run the new call nested inside
    the earlier one.

    ``running_s`` is how long the abandoned call has run in total (its budget plus the time since
    it timed out) and ``budget_s`` is that budget, so a caller can tell a slow call from one that
    never returns.
    """

    def __init__(self, message: str, running_s: float, budget_s: float) -> None:
        super().__init__(message)
        self.running_s = running_s
        self.budget_s = budget_s


class Marshal:
    """Runs a callable on the FreeCAD execution thread and waits (bounded) for its result.

    With ``InlineExecutor`` the callable runs synchronously and the wait never blocks, so the
    budget is not enforced; the timeout is real only with an executor whose ``submit`` hands
    off to another thread (``ThreadExecutor``) or to a Qt pump. A call that timed out stays
    abandoned until it finishes; ``call`` refuses with ``MarshalBusy`` meanwhile.
    """

    def __init__(self, executor: Executor) -> None:
        self._executor = executor
        self._state_lock = threading.Lock()
        self._abandoned: threading.Event | None = None
        self._abandoned_at = 0.0
        self._abandoned_budget_s = 0.0

    def call(self, fn: Callable[[], T], timeout_s: float) -> T:
        with self._state_lock:
            if self._abandoned is not None:
                if not self._abandoned.is_set():
                    raise MarshalBusy(
                        "an earlier call is still running in FreeCAD",
                        running_s=self._abandoned_budget_s + time.monotonic() - self._abandoned_at,
                        budget_s=self._abandoned_budget_s,
                    )
                self._abandoned = None
        result: list[T] = []
        error: list[BaseException] = []
        done = threading.Event()

        def _run() -> None:
            try:
                result.append(fn())
            except BaseException as exc:  # noqa: BLE001 - captured, re-raised on the caller thread
                error.append(exc)
            finally:
                done.set()

        self._executor.submit(_run)
        if not done.wait(timeout_s):
            with self._state_lock:
                self._abandoned = done
                self._abandoned_at = time.monotonic()
                self._abandoned_budget_s = timeout_s
            raise MarshalTimeout(f"marshaled call exceeded {timeout_s}s")
        if error:
            raise error[0]
        return result[0]
