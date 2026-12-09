"""The headless worker started with ``python -m``, against a FreeCAD that cleans ``__main__``.

FreeCAD 26.3 runs ``Transient.cleanup`` (FreeCADInit.py) on the namespace that first imports it:
every module-valued global except ``FreeCAD``, ``App``, ``os``, ``sys``, ``traceback`` and
``inspect`` is deleted. The stub below does the same, so this runs without FreeCAD installed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO_SRC = Path(__file__).resolve().parents[2] / "src"
CLEANING_FREECAD = """\
import __main__
import types

KEEP = {"__builtins__", "FreeCAD", "App", "os", "sys", "traceback", "inspect"}
for name in [n for n, v in vars(__main__).items() if isinstance(v, types.ModuleType)]:
    if name not in KEEP:
        delattr(__main__, name)


def Version():
    return ["26", "3", "0", "stub"]
"""


def test_Should_report_its_port_When_freecad_cleans_the_main_namespace_on_import(tmp_path):
    # Arrange
    (tmp_path / "FreeCAD.py").write_text(CLEANING_FREECAD, encoding="utf-8")
    environment = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join([str(tmp_path), str(REPO_SRC)]),
        "FREECAD_BUDDY_WORKDIR": str(tmp_path / "workdir"),
    }
    command = [sys.executable, "-m", "freecad_buddy.hosts.headless.worker"]

    # Act
    result = subprocess.run(
        command,
        input=b"token\n",
        capture_output=True,
        env=environment,
        timeout=60,
        check=False,
    )

    # Assert
    assert result.returncode == 0, result.stderr.decode()
    port_line = result.stdout.decode().splitlines()[0]
    assert isinstance(json.loads(port_line)["port"], int)
