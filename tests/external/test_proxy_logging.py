"""The proxy writes each log record once: no second copy through a root handler (D-5)."""

from __future__ import annotations

import subprocess
import sys

_SCRIPT = """
import logging
from freecad_buddy.adapters.mcp_server import configure_stderr_logging
configure_stderr_logging()
logging.error("a library calls the module-level logger")
logging.getLogger("freecad_buddy.hosts.gui_external").warning("FreeCAD pid 7 has exited")
"""


def test_Should_write_a_record_once_When_a_library_installs_a_root_handler():
    # Arrange
    command = [sys.executable, "-c", _SCRIPT]

    # Act
    completed = subprocess.run(command, capture_output=True, text=True, check=True, timeout=60)

    # Assert
    assert completed.stderr.count("FreeCAD pid 7 has exited") == 1
    assert completed.stderr.count("a library calls the module-level logger") == 1


_WORKER_SCRIPT = _SCRIPT.replace(
    "from freecad_buddy.adapters.mcp_server import configure_stderr_logging\n"
    "configure_stderr_logging()",
    "from freecad_buddy.hosts.headless.worker import _configure_stderr_logging\n"
    "_configure_stderr_logging()",
)


def test_Should_write_a_worker_record_once_When_a_library_installs_a_root_handler():
    # Arrange
    command = [sys.executable, "-c", _WORKER_SCRIPT]

    # Act
    completed = subprocess.run(command, capture_output=True, text=True, check=True, timeout=60)

    # Assert
    assert completed.stderr.count("FreeCAD pid 7 has exited") == 1
