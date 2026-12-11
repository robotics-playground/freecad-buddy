"""``main_guard`` keeps a ``__main__`` script's names alive through FreeCAD's Init cleanup.

FreeCAD 26.3's ``Transient.cleanup`` deletes every module bound in ``__main__`` on the first
``import FreeCAD``. A stand-in module does the same deletion here, so no FreeCAD is needed: the
script dies with ``NameError`` unguarded and runs to its end guarded.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

_CLEANUP_STAND_IN = """\
import sys
import types

main = sys.modules["__main__"].__dict__
for name in [n for n, ref in main.items() if isinstance(ref, types.ModuleType)]:
    if name not in ("os", "sys"):
        del main[name]
"""

_SCRIPT = """\
import json
import os
import sys

sys.path.insert(0, {repo_root!r})
sys.path.insert(0, {here!r})
{guard}

def main():
    import fake_freecad  # noqa: F401
    print(json.dumps({{"name": __name__}}))
    return 3


if os.environ.get("FCB_TEST_RUN_FLAG") == "1":
    sys.exit(main())
"""

_GUARD = """\
from benchmarks.harness import main_guard

main_guard.rerun_outside_main(__name__, __file__, "FCB_TEST_RUN_FLAG")
"""


def _run(tmp_path: Path, guard: str, flag_set: bool) -> subprocess.CompletedProcess:
    """Run the script as ``__main__``; ``flag_set`` puts the run flag into the child env."""
    (tmp_path / "fake_freecad.py").write_text(_CLEANUP_STAND_IN, encoding="utf-8")
    script = tmp_path / "scorer.py"
    script.write_text(
        _SCRIPT.format(repo_root=str(REPO_ROOT), here=str(tmp_path), guard=guard),
        encoding="utf-8",
    )
    env = {key: value for key, value in os.environ.items() if key != "FCB_TEST_RUN_FLAG"}
    if flag_set:
        env["FCB_TEST_RUN_FLAG"] = "1"
    return subprocess.run(
        [sys.executable, str(script)], capture_output=True, text=True, env=env, timeout=60
    )


def test_should_fail_with_name_error_when_a_main_script_is_unguarded(tmp_path):
    # Arrange
    guard = ""

    # Act
    completed = _run(tmp_path, guard, flag_set=True)

    # Assert
    assert completed.returncode == 1
    assert "NameError: name 'json' is not defined" in completed.stderr


def test_should_rerun_under_the_file_stem_with_its_exit_code_when_the_script_is_guarded(
    tmp_path,
):
    # Arrange
    guard = textwrap.dedent(_GUARD)

    # Act
    completed = _run(tmp_path, guard, flag_set=False)

    # Assert
    assert completed.returncode == 3, completed.stderr
    assert completed.stdout.strip() == '{"name": "scorer"}'


def test_should_return_at_once_when_the_caller_is_not_main(monkeypatch):
    # Arrange
    sys.path.insert(0, str(REPO_ROOT))
    from benchmarks.harness import main_guard

    monkeypatch.delenv("FCB_TEST_RUN_FLAG", raising=False)

    # Act
    main_guard.rerun_outside_main("scorer", "/nonexistent/scorer.py", "FCB_TEST_RUN_FLAG")

    # Assert
    assert "FCB_TEST_RUN_FLAG" not in os.environ
