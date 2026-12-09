from __future__ import annotations

import os

from freecad_buddy.usecases.process import pid_alive


def test_Should_report_dead_When_the_pid_does_not_fit_a_windows_process_id(monkeypatch):
    # Arrange
    monkeypatch.setattr(os, "name", "nt")
    oversized_pid = 2**32

    # Act
    alive = pid_alive(oversized_pid)

    # Assert
    assert alive is False
