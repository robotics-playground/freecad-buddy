"""Qt main-thread executor: the ``Marshal`` pump for the GUI host.

Constructed on the Qt main thread. ``submit`` is called from the listener accept thread and
posts a ``_CallEvent`` (``postEvent`` is thread-safe); ``customEvent`` runs the callable on the
main thread. This mirrors FreeCAD's own ``postEvent``/``customEvent`` main-thread handoff — Qt
lives only in the host per the ring rules.
"""

from __future__ import annotations

import logging
from collections import deque
from typing import Callable

from PySide import QtCore

logger = logging.getLogger("freecad_buddy.pump")

_CALL_EVENT_TYPE = QtCore.QEvent.Type(QtCore.QEvent.registerEventType())


class _CallEvent(QtCore.QEvent):
    """Carries a zero-arg callable to run on the Qt main thread."""

    def __init__(self, fn: Callable[[], None]) -> None:
        super().__init__(_CALL_EVENT_TYPE)
        self.fn = fn


class QtMainThreadExecutor(QtCore.QObject):
    """``Executor`` that runs submitted callables on the Qt main thread via ``postEvent``."""

    def __init__(self) -> None:
        super().__init__()
        self._running = False
        self._deferred: deque[Callable[[], None]] = deque()

    def submit(self, fn: Callable[[], None]) -> None:
        QtCore.QCoreApplication.postEvent(self, _CallEvent(fn))

    def customEvent(self, event: QtCore.QEvent) -> None:
        if not isinstance(event, _CallEvent):
            return
        # FreeCAD pumps Qt events inside long calls (openDocument), which delivers a posted
        # call here while another still runs. Running it nested would mutate the document
        # inside the outer call's transaction and block on the registry lock the outer call holds.
        # The marshal already refuses to post during a timed-out call, so this queue is the second
        # guard. It covers only nesting inside a bridge call: a pump run by the user's own GUI
        # action (File > Open, a GUI recompute) is not tracked here.
        if self._running:
            self._deferred.append(event.fn)
            return
        self._running = True
        try:
            run = event.fn
            while True:
                try:
                    run()
                except Exception:  # noqa: BLE001 - one failed call must not strand the queued ones
                    logger.exception("a bridge call raised on the main thread")
                if not self._deferred:
                    return
                run = self._deferred.popleft()
        finally:
            self._running = False
