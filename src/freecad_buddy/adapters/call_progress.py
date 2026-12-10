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
from collections.abc import Callable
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
    """What the queue and the ticker share about one call: its state and its cancel flag.

    ``before_send`` is a last check the queue runs when the call's turn comes; an envelope it
    returns answers the call without sending it. ``after_send`` sees the answer while the queue
    is still held, so what it records is visible to the next call's ``before_send``.
    """

    def __init__(
        self,
        before_send: Callable[[], ResultEnvelope | None] | None = None,
        after_send: Callable[[ResultEnvelope], None] | None = None,
    ) -> None:
        self._started = time.monotonic()
        self.state = QUEUED
        self.cancelled = threading.Event()
        self.before_send = before_send
        self.after_send = after_send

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


async def _flag_cancel(progress: CallProgress) -> None:
    """Set the cancel flag when this scope ends, even while the call is shielded.

    The scope also ends when the call completes; the flag matters only while the call is queued.
    """
    try:
        await anyio.sleep_forever()
    finally:
        progress.cancelled.set()


async def dispatch_with_progress(
    registry: _Dispatcher,
    tool_name: str,
    args: dict,
    target: ProgressTarget | None = None,
    *,
    before_send: Callable[[], ResultEnvelope | None] | None = None,
    after_send: Callable[[ResultEnvelope], None] | None = None,
) -> ResultEnvelope:
    """Run ``registry.dispatch`` in a thread; tick progress to ``target`` while it waits or runs.

    A cancel sets the call's cancel flag. A call still queued sees it within a poll slice and is
    never sent. A call already sent to FreeCAD cannot be recalled: the thread is not abandoned, so
    the caller's bookkeeping after this function still runs when that call ends, and the queue
    stays held until then.
    """
    progress = CallProgress(before_send, after_send)
    context_token = current_progress.set(progress)
    envelope: ResultEnvelope | None = None
    try:
        try:
            async with anyio.create_task_group() as group:
                group.start_soon(_flag_cancel, progress)
                if target is not None:
                    group.start_soon(_tick, progress, target, PROGRESS_INTERVAL_S)
                envelope = await anyio.to_thread.run_sync(
                    lambda: registry.dispatch(tool_name, args)
                )
                group.cancel_scope.cancel()
        except BaseExceptionGroup as failure:
            if len(failure.exceptions) == 1:
                raise failure.exceptions[0] from None
            raise
        except anyio.get_cancelled_exc_class():
            # A cancel that lands after FreeCAD answered must not discard the answer: the caller
            # records it (audit, suspect set) and then raises the cancel through surface_cancel.
            if envelope is None:
                raise
        return envelope
    finally:
        current_progress.reset(context_token)


async def surface_cancel() -> None:
    """Raise the client's cancel once the caller's bookkeeping is done.

    The SDK has already answered a cancelled request; a handler that then returns normally makes
    it answer twice and end the session. The cancel must leave the handler as an exception.
    """
    await anyio.lowlevel.checkpoint_if_cancelled()


async def dispatch_tool_call(
    server: Any,
    registry: _Dispatcher,
    tool_name: str,
    args: dict,
    *,
    before_send: Callable[[], ResultEnvelope | None] | None = None,
    after_send: Callable[[ResultEnvelope], None] | None = None,
) -> ResultEnvelope:
    """``dispatch_with_progress`` for the request ``server`` is handling now."""
    return await dispatch_with_progress(
        registry,
        tool_name,
        args,
        progress_target(server),
        before_send=before_send,
        after_send=after_send,
    )
