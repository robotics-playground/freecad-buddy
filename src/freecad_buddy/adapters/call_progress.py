"""Async dispatch of one tool call at the queue owner, with progress and cancel (AD-27).

The process that owns the ``RpcClient`` queue runs each blocking ``registry.dispatch`` off the
event loop. While the call waits or runs it sends ``notifications/progress`` every
``PROGRESS_INTERVAL_S``, only when the request carried a ``progressToken``. A client cancel stops
the wait in the queue, so a call cancelled while queued is never sent to FreeCAD.
"""

from __future__ import annotations

import contextvars
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Protocol

import anyio

from freecad_buddy.contracts import ResultEnvelope

logger = logging.getLogger("freecad_buddy.adapters.call_progress")

# Claude Code aborts a call after 30 s without a message; 5 s keeps six ticks inside that floor.
PROGRESS_INTERVAL_S = 5.0

QUEUED = "queued"
RUNNING = "running"


class CallProgress:
    """What the queue and the ticker share about one call: its state and its cancel flag."""

    def __init__(self) -> None:
        self._started = time.monotonic()
        self.state = QUEUED
        self.cancelled = threading.Event()

    def mark_running(self) -> None:
        self.state = RUNNING

    def elapsed_s(self) -> float:
        return time.monotonic() - self._started

    def message(self) -> str:
        return f"{self.state}, {self.elapsed_s():.0f} s elapsed"


# anyio copies the context into the worker thread, so the queue finds the call's progress without
# a change to the handler signature.
current_progress: contextvars.ContextVar[CallProgress | None] = contextvars.ContextVar(
    "current_progress", default=None
)


class _Dispatcher(Protocol):
    def dispatch(self, name: str, args: dict) -> ResultEnvelope: ...


@dataclass(frozen=True)
class ProgressTarget:
    """Where progress goes: the client session, the request it answers and the client's token."""

    session: Any
    request_id: Any
    token: str | int


def progress_target(server: Any) -> ProgressTarget | None:
    """The target for the request ``server`` is handling; ``None`` without a progress token."""
    try:
        context = server.request_context
    except LookupError:
        return None
    token = context.meta.progressToken if context.meta is not None else None
    if token is None:
        return None
    return ProgressTarget(session=context.session, request_id=context.request_id, token=token)


async def _tick(progress: CallProgress, target: ProgressTarget, interval_s: float) -> None:
    while True:
        await anyio.sleep(interval_s)
        try:
            await target.session.send_progress_notification(
                target.token,
                progress.elapsed_s(),
                None,
                progress.message(),
                related_request_id=target.request_id,
            )
        except Exception:  # noqa: BLE001 - a lost notification must not fail the call
            logger.warning("progress notification failed; no more are sent", exc_info=True)
            return


async def dispatch_with_progress(
    registry: _Dispatcher,
    tool_name: str,
    args: dict,
    target: ProgressTarget | None = None,
    *,
    interval_s: float | None = None,
) -> ResultEnvelope:
    """Run ``registry.dispatch`` in a thread; tick progress to ``target`` while it waits or runs.

    A cancel abandons the thread, so a call already sent to FreeCAD keeps running and holds the
    queue until it ends; a call still queued sees the cancel flag and is never sent.
    """
    progress = CallProgress()
    current_progress.set(progress)
    finished = False
    try:
        async with anyio.create_task_group() as group:
            if target is not None:
                group.start_soon(
                    _tick,
                    progress,
                    target,
                    PROGRESS_INTERVAL_S if interval_s is None else interval_s,
                )
            envelope = await anyio.to_thread.run_sync(
                lambda: registry.dispatch(tool_name, args), abandon_on_cancel=True
            )
            finished = True
            group.cancel_scope.cancel()
        return envelope
    finally:
        if not finished:
            progress.cancelled.set()


async def dispatch_tool_call(
    server: Any, registry: _Dispatcher, tool_name: str, args: dict
) -> ResultEnvelope:
    """``dispatch_with_progress`` for the request ``server`` is handling now."""
    return await dispatch_with_progress(registry, tool_name, args, progress_target(server))
