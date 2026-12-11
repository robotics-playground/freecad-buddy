"""``phase_clock`` records phase durations only inside a collector (no FreeCAD)."""

from __future__ import annotations

import threading
import time

import pytest

from freecad_buddy.usecases import phase_clock


def test_should_not_read_the_clock_and_yield_nothing_when_no_collector_is_active(monkeypatch):
    # Arrange
    def clock_read():
        raise AssertionError("the clock was read with no collector active")

    monkeypatch.setattr(phase_clock.time, "perf_counter", clock_read)
    entered = []

    # Act
    with phase_clock.phase("snapshot") as value:
        entered.append(value)

    # Assert
    assert entered == [None]


def test_should_add_the_durations_in_milliseconds_when_a_phase_runs_twice_in_a_collector():
    # Arrange
    pause_s = 0.02

    # Act
    with phase_clock.collect() as sample:
        with phase_clock.phase("post_verify"):
            time.sleep(pause_s)
        with phase_clock.phase("post_verify"):
            time.sleep(pause_s)

    # Assert
    assert list(sample) == ["post_verify"]
    assert sample["post_verify"] >= 2 * pause_s * 1000.0


def test_should_record_the_phase_and_reraise_when_the_timed_block_raises():
    # Arrange
    def act():
        with phase_clock.phase("fingerprint_after"):
            raise ValueError("unreadable shape")

    # Act
    with phase_clock.collect() as sample:
        with pytest.raises(ValueError):
            act()

    # Assert
    assert "fingerprint_after" in sample


def test_should_stop_recording_when_the_collector_block_ends():
    # Arrange
    with phase_clock.collect() as first:
        pass

    # Act
    with phase_clock.phase("snapshot"):
        pass

    # Assert
    assert first == {}


def test_should_not_record_into_another_threads_collector_when_a_phase_runs_on_this_thread():
    # Arrange
    started = threading.Event()
    release = threading.Event()
    other: dict = {}

    def collect_on_other_thread():
        with phase_clock.collect() as sample:
            started.set()
            release.wait(5)
        other.update(sample)

    worker = threading.Thread(target=collect_on_other_thread)
    worker.start()
    started.wait(5)

    # Act
    with phase_clock.phase("gate_fingerprint"):
        pass
    release.set()
    worker.join(5)

    # Assert
    assert other == {}


def test_should_cost_under_50_microseconds_per_phase_when_no_collector_is_active():
    # Arrange
    calls = 20_000

    # Act
    start = time.perf_counter()
    for _ in range(calls):
        with phase_clock.phase("snapshot"):
            pass
    per_call_s = (time.perf_counter() - start) / calls

    # Assert
    assert per_call_s < 50e-6
