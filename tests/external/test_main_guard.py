"""``main_guard`` keeps a ``__main__`` script's names alive through FreeCAD's Init cleanup.

FreeCAD 26.3's ``Transient.cleanup`` deletes every module bound in ``__main__`` on the first
``import FreeCAD``. A stand-in module does the same deletion here, so no FreeCAD is needed: the
script dies with ``NameError`` unguarded and runs to its end guarded.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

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


# The in-FreeCAD scripts proven to die as ``__main__`` on 26.3, plus the two overhead scripts.
# Their opt-in check reads only the flag, so one that loses its guard exits 0 without running.
_GUARDED_SCRIPTS = (
    "benchmarks/g0/collect_evidence_infc.py",
    "benchmarks/g0/export-fault-injection/score_export_verify.py",
    "benchmarks/g0/fault-injection/score_verify_shape.py",
    "benchmarks/g2/fault-injection/score_g2_infc.py",
    "benchmarks/overhead/build_reference.py",
    "benchmarks/overhead/measure_overhead.py",
)
_FREECAD_SIDE_MODULES = ("FreeCAD", "Part", "freecad_buddy")


def _guard_position(tree: ast.Module) -> tuple[int | None, int | None, str | None]:
    """The module-level index of the guard call, of the first FreeCAD-side import, and the flag
    string the guard passes (``None`` for each that is absent)."""
    flags: dict[str, str] = {}
    guard_at = first_import_at = flag = None
    for index, node in enumerate(tree.body):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            for target in node.targets:
                if isinstance(target, ast.Name) and isinstance(node.value.value, str):
                    flags[target.id] = node.value.value
        modules = []
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules = [node.module]
        if first_import_at is None and any(
            m.split(".")[0] in _FREECAD_SIDE_MODULES for m in modules
        ):
            first_import_at = index
        call = node.value if isinstance(node, ast.Expr) else None
        if (
            guard_at is None
            and isinstance(call, ast.Call)
            and ast.unparse(call.func) == "main_guard.rerun_outside_main"
            and [ast.unparse(arg) for arg in call.args[:2]] == ["__name__", "__file__"]
            and len(call.args) == 3
            and isinstance(call.args[2], ast.Name)
        ):
            guard_at = index
            flag = flags.get(call.args[2].id)
    return guard_at, first_import_at, flag


@pytest.mark.parametrize("script", _GUARDED_SCRIPTS)
def test_should_guard_before_any_freecad_import_when_the_script_runs_in_freecad(script):
    # Arrange
    tree = ast.parse((REPO_ROOT / script).read_text(encoding="utf-8"))

    # Act
    guard_at, first_import_at, flag = _guard_position(tree)

    # Assert
    assert guard_at is not None, f"{script} lost its main_guard.rerun_outside_main call"
    assert first_import_at is None or guard_at < first_import_at
    assert flag and flag.startswith("FREECAD_BUDDY_"), f"{script} guard flag {flag!r}"


def test_should_return_at_once_when_the_caller_is_not_main(monkeypatch):
    # Arrange
    sys.path.insert(0, str(REPO_ROOT))
    from benchmarks.harness import main_guard

    monkeypatch.delenv("FCB_TEST_RUN_FLAG", raising=False)

    # Act
    main_guard.rerun_outside_main("scorer", "/nonexistent/scorer.py", "FCB_TEST_RUN_FLAG")

    # Assert
    assert "FCB_TEST_RUN_FLAG" not in os.environ
