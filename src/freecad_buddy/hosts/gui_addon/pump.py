"""Qt main-thread executor: the ``Marshal`` pump for the GUI host.

Constructed on the Qt main thread. ``submit`` is called from the listener accept thread and
posts a ``_CallEvent`` (``postEvent`` is thread-safe); ``customEvent`` runs the callable on the
main thread. This mirrors FreeCAD's own ``postEvent``/``customEvent`` main-thread handoff — Qt
lives only in the host per the ring rules.
"""

from __future__ import annotations

from collections import deque
from typing import Callable

from PySide import QtCore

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
        if self._running:
            self._deferred.append(event.fn)
            return
        self._running = True
        try:
            event.fn()
            while self._deferred:
                self._deferred.popleft()()
        finally:
            self._running = False
