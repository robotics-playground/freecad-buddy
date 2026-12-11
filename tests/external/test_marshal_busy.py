"""Marshal refuses a new call while a timed-out call still runs (story 14.4b, AD-27).

FreeCAD pumps Qt events inside long operations, so a second submitted call would run nested on
the main thread inside the first. The marshal must therefore not submit while an abandoned call
is unfinished.
"""

from __future__ import annotations

import pytest

from freecad_buddy.adapters.marshal import Marshal, MarshalBusy, MarshalTimeout


class HeldExecutor:
    """Mirrors ``postEvent``: holds callables until ``run_held``, or runs them when ``auto``."""

    def __init__(self) -> None:
        self.held: list = []
        self.submitted = 0
        self.auto = False

    def submit(self, fn) -> None:
        self.submitted += 1
        if self.auto:
            fn()
        else:
            self.held.append(fn)

    def run_held(self) -> None:
        while self.held:
            self.held.pop(0)()


def _timed_out_marshal() -> tuple[Marshal, HeldExecutor]:
    executor = HeldExecutor()
    marshal = Marshal(executor)
    with pytest.raises(MarshalTimeout):
        marshal.call(lambda: "first", 0.05)
    return marshal, executor


def test_Should_refuse_without_submitting_When_a_timed_out_call_still_runs():
    # Arrange
    target, executor = _timed_out_marshal()

    # Act
    def act():
        return target.call(lambda: "second", 0.05)

    # Assert
    with pytest.raises(MarshalBusy):
        act()
    assert executor.submitted == 1


def test_Should_stay_busy_When_refused_repeatedly_before_the_abandoned_call_finishes():
    # Arrange
    target, executor = _timed_out_marshal()
    outcomes = []

    # Act
    for _ in range(3):
        try:
            target.call(lambda: "again", 0.05)
        except MarshalBusy:
            outcomes.append("busy")

    # Assert
    assert outcomes == ["busy"] * 3
    assert executor.submitted == 1


def test_Should_accept_calls_again_When_the_timed_out_call_has_finished():
    # Arrange
    target, executor = _timed_out_marshal()
    executor.run_held()
    executor.auto = True

    # Act
    result = target.call(lambda: "second", 0.5)

    # Assert
    assert result == "second"


def test_Should_not_refuse_When_the_earlier_call_finished_within_its_budget():
    # Arrange
    executor = HeldExecutor()
    executor.auto = True
    target = Marshal(executor)
    target.call(lambda: "first", 0.5)

    # Act
    result = target.call(lambda: "second", 0.5)

    # Assert
    assert result == "second"


def test_Should_return_bridge_busy_When_a_handler_marshal_refuses_inside_dispatch():
    # Arrange
    from freecad_buddy.adapters.rpc_dispatch import MethodRegistry, RpcMethod

    inner, executor = _timed_out_marshal()
    registry = MethodRegistry()
    registry.register(
        RpcMethod(name="script_exec", handler=lambda **_p: inner.call(lambda: "again", 0.05))
    )

    # Act
    envelope = registry.dispatch("script_exec", {})

    # Assert
    assert envelope["status"] == "TIMEOUT"
    assert envelope["detail"]["code"] == "bridge.busy"
    assert envelope["detail"]["data"]["started"] is False
    assert envelope["detail"]["data"]["earlier_call_running"] is True
    assert executor.submitted == 1


def test_Should_report_how_long_the_abandoned_call_has_run_When_a_call_is_refused():
    # Arrange
    target, _executor = _timed_out_marshal()

    # Act
    with pytest.raises(MarshalBusy) as refused:
        target.call(lambda: "again", 0.05)

    # Assert
    assert refused.value.budget_s == 0.05
    assert refused.value.running_s >= 0.05


def test_Should_name_a_hung_freecad_only_past_twice_the_budget_When_building_the_busy_envelope():
    # Arrange
    from freecad_buddy.adapters.rpc_dispatch import busy_envelope

    # Act
    within = busy_envelope(running_s=2.0, budget_s=1.0)
    past = busy_envelope(running_s=2.5, budget_s=1.0)
    unknown = busy_envelope()

    # Assert
    assert "hung" not in within["detail"]["message"]
    assert "FreeCAD may be hung" in past["detail"]["message"]
    assert past["detail"]["data"] == {
        "started": False,
        "earlier_call_running": True,
        "running_s": 2.5,
        "budget_s": 1.0,
    }
    assert unknown["detail"]["data"] == {"started": False, "earlier_call_running": True}
