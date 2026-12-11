"""The Qt pump never runs a call event nested inside a running call (story 14.4b, AD-27).

Qt is unavailable outside FreeCAD, so a stub ``PySide.QtCore`` stands in. ``customEvent`` is
called directly, which is what Qt does when FreeCAD pumps events inside a long operation.
"""

from __future__ import annotations

import importlib
import sys
import types

import pytest


class _QEvent:
    class Type(int):
        pass

    _next_type = 1000

    @classmethod
    def registerEventType(cls) -> int:
        cls._next_type += 1
        return cls._next_type

    def __init__(self, event_type) -> None:
        self._type = event_type


class _QObject:
    def __init__(self) -> None:
        pass


class _QCoreApplication:
    posted: list = []

    @classmethod
    def postEvent(cls, receiver, event) -> None:
        cls.posted.append((receiver, event))


@pytest.fixture
def pump(monkeypatch):
    qtcore = types.ModuleType("PySide.QtCore")
    qtcore.QEvent = _QEvent
    qtcore.QObject = _QObject
    qtcore.QCoreApplication = _QCoreApplication
    package = types.ModuleType("PySide")
    package.QtCore = qtcore
    monkeypatch.setitem(sys.modules, "PySide", package)
    monkeypatch.setitem(sys.modules, "PySide.QtCore", qtcore)
    monkeypatch.delitem(sys.modules, "freecad_buddy.hosts.gui_addon.pump", raising=False)
    module = importlib.import_module("freecad_buddy.hosts.gui_addon.pump")
    yield module
    sys.modules.pop("freecad_buddy.hosts.gui_addon.pump", None)


def test_Should_run_the_nested_call_after_the_outer_returns_When_an_event_arrives_during_a_call(
    pump,
):
    # Arrange
    target = pump.QtMainThreadExecutor()
    order: list[str] = []

    def inner() -> None:
        order.append("inner")

    def outer() -> None:
        order.append("outer-start")
        target.customEvent(pump._CallEvent(inner))
        order.append("outer-end")

    # Act
    target.customEvent(pump._CallEvent(outer))

    # Assert
    assert order == ["outer-start", "outer-end", "inner"]


def test_Should_keep_arrival_order_When_several_events_arrive_during_a_call(pump):
    # Arrange
    target = pump.QtMainThreadExecutor()
    order: list[str] = []

    def outer() -> None:
        for name in ("a", "b", "c"):
            target.customEvent(pump._CallEvent(lambda name=name: order.append(name)))

    # Act
    target.customEvent(pump._CallEvent(outer))

    # Assert
    assert order == ["a", "b", "c"]


def test_Should_run_a_later_event_at_once_When_no_call_is_running(pump):
    # Arrange
    target = pump.QtMainThreadExecutor()
    order: list[str] = []
    target.customEvent(pump._CallEvent(lambda: order.append("first")))

    # Act
    target.customEvent(pump._CallEvent(lambda: order.append("second")))

    # Assert
    assert order == ["first", "second"]


def test_Should_run_the_queued_calls_and_reset_the_flag_When_the_outer_call_raises(pump):
    # Arrange
    target = pump.QtMainThreadExecutor()
    order: list[str] = []

    def failing() -> None:
        target.customEvent(pump._CallEvent(lambda: order.append("queued")))
        raise RuntimeError("boom")

    # Act
    target.customEvent(pump._CallEvent(failing))
    target.customEvent(pump._CallEvent(lambda: order.append("after")))

    # Assert
    assert order == ["queued", "after"]


def test_Should_run_the_next_queued_call_When_a_queued_call_raises(pump):
    # Arrange
    target = pump.QtMainThreadExecutor()
    order: list[str] = []

    def failing() -> None:
        raise RuntimeError("boom")

    def outer() -> None:
        target.customEvent(pump._CallEvent(failing))
        target.customEvent(pump._CallEvent(lambda: order.append("third")))

    # Act
    target.customEvent(pump._CallEvent(outer))

    # Assert
    assert order == ["third"]
