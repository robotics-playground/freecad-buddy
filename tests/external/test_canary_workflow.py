"""``canary.yml`` keeps its contract (external / pytest, no FreeCAD).

The weekly canary tracks the next FreeCAD development line and may fail without blocking a pull
request (AD-11). It runs the newest weekly AppImage. The tests pin the triggers, the AppImage
download, the install line, the two suite commands, the suite conditions, and the keys allowed at
workflow, job and step level. A `run` may not contain `||`, `set +e` or a write to `$GITHUB_ENV`.
Other changes to what a step does are not checked here.
"""

from __future__ import annotations

import shlex
from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
CANARY_WORKFLOW = WORKFLOWS / "canary.yml"
CI_WORKFLOW = WORKFLOWS / "ci.yml"

_INSTALL_MARKER = "pip install"
_CI_SUITE_TARGETS = {
    "In-FreeCAD suite": "freecadcmd tests/run_tests.py",
    "External suite": "pytest tests/external",
}
_STEP_CONDITIONS = {
    "In-FreeCAD suite": "${{ !cancelled() && steps.install.outcome == 'success' }}",
    "External suite": "${{ !cancelled() && steps.install.outcome == 'success' }}",
}
# Allowlists, not denylists: any other key (`env`, `shell`, `defaults`, `continue-on-error`,
# `working-directory`) can make a suite run nothing or exit 0, for example
# `env: PYTEST_ADDOPTS: --co` collects the tests, runs none and exits 0.
# PyYAML reads the workflow key `on` as the boolean True.
_WORKFLOW_KEYS = {"name", True, "jobs", "permissions"}
_JOB_KEYS = {"runs-on", "timeout-minutes", "steps"}
_STEP_KEYS = {"name", "id", "uses", "with", "run", "if", "timeout-minutes"}
_MASKING_TEXT = ("||", "set +e", "GITHUB_ENV")


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key_node, deep=deep) for key_node, _ in node.value]
        duplicates = sorted({str(key) for key in keys if keys.count(key) > 1})
        if duplicates:
            raise yaml.constructor.ConstructorError(None, None, f"duplicate keys {duplicates}")
        return super().construct_mapping(node, deep=deep)


def _load(path: Path) -> dict:
    return yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)  # noqa: S506


def _canary_job() -> dict:
    jobs = _load(CANARY_WORKFLOW)["jobs"]
    assert len(jobs) == 1, f"the canary is one job, found {list(jobs)}"
    return next(iter(jobs.values()))


def _step_starting(steps: list[dict], name_prefix: str) -> dict:
    matches = [s for s in steps if s.get("name", "").startswith(name_prefix)]
    assert len(matches) == 1, f"expected one step named '{name_prefix}...', found {len(matches)}"
    return matches[0]


def _install_lines(steps: list[dict]) -> list[str]:
    return [s["run"] for s in steps if _INSTALL_MARKER in s.get("run", "")]


def _installed_packages(line: str) -> list[str]:
    """The names the last ``pip install`` of ``line`` installs, without options or their values."""
    tokens = shlex.split(line)
    last_install = len(tokens) - 1 - tokens[::-1].index("install")
    packages, skip_value = [], False
    for token in tokens[last_install + 1 :]:
        if token == "&&":
            break
        if skip_value:
            skip_value = False
        elif token == "--target":
            skip_value = True
        elif not token.startswith("--"):
            packages.append(token)
    return packages


def test_should_have_unique_keys_when_canary_yml_is_parsed():
    # Arrange
    path = CANARY_WORKFLOW

    # Act
    workflow = _load(path)

    # Assert
    assert "jobs" in workflow


def test_should_run_only_on_schedule_and_dispatch_when_canary_yml_is_read():
    # Arrange
    workflow = _load(CANARY_WORKFLOW)

    # Act
    triggers = workflow[True] if True in workflow else workflow["on"]

    # Assert
    assert sorted(triggers) == ["schedule", "workflow_dispatch"]


def test_should_extract_the_newest_weekly_appimage_when_the_job_is_set_up():
    # Arrange
    steps = _canary_job()["steps"]

    # Act
    setup = _step_starting(steps, "Extract the latest weekly AppImage")["run"]

    # Assert
    assert 'startswith("weekly-")' in setup
    assert "--repo FreeCAD/FreeCAD" in setup
    assert "*-Linux-x86_64.AppImage" in setup
    assert "--appimage-extract" in setup
    assert not any("micromamba" in step.get("uses", "") for step in steps)


def test_should_install_the_ci_headless_dependency_line_when_the_packages_are_installed():
    # Arrange
    ci_steps = _load(CI_WORKFLOW)["jobs"]["headless"]["steps"]
    canary_steps = _canary_job()["steps"]

    # Act
    ci_lines = _install_lines(ci_steps)
    canary_lines = _install_lines(canary_steps)

    # Assert
    assert len(canary_lines) == 1, f"expected one install step, found {len(canary_lines)}"
    assert _installed_packages(canary_lines[0]) == _installed_packages(ci_lines[-1])


def test_should_run_the_ci_suites_when_the_canary_steps_are_read():
    # Arrange
    canary_steps = _canary_job()["steps"]
    ci_steps = _load(CI_WORKFLOW)["jobs"]["headless"]["steps"]

    # Act
    canary_commands = {
        name: _step_starting(canary_steps, name)["run"].strip() for name in _STEP_CONDITIONS
    }
    ci_commands = {name: _step_starting(ci_steps, name)["run"].strip() for name in _STEP_CONDITIONS}

    # Assert
    for name, target in _CI_SUITE_TARGETS.items():
        assert ci_commands[name].endswith(target), ci_commands[name]
        assert canary_commands[name].endswith(target), canary_commands[name]
        assert "freecad-app/AppRun" in canary_commands[name]


def test_should_not_hide_a_failure_when_canary_yml_is_read():
    # Arrange
    workflow = _load(CANARY_WORKFLOW)
    job = _canary_job()
    steps = job["steps"]

    scopes = [("workflow", workflow, _WORKFLOW_KEYS), ("job", job, _JOB_KEYS)]
    scopes += [(f"step {i}", step, _STEP_KEYS) for i, step in enumerate(steps)]

    # Act
    unexpected_keys = {
        scope: sorted(map(str, set(node) - allowed))
        for scope, node, allowed in scopes
        if set(node) - allowed
    }
    masking_commands = [
        step["run"] for step in steps if any(text in step.get("run", "") for text in _MASKING_TEXT)
    ]

    # Assert
    assert unexpected_keys == {}, f"keys outside the allowlist: {unexpected_keys}"
    assert masking_commands == [], f"commands hiding an exit code: {masking_commands}"


def test_should_run_the_suites_after_a_failed_suite_only_when_the_install_succeeded():
    # Arrange
    job = _canary_job()
    steps = job["steps"]

    # Act
    conditions = {
        name: _step_starting(steps, name).get("if", "").strip() for name in _STEP_CONDITIONS
    }

    # Assert
    assert conditions == _STEP_CONDITIONS
    assert "if" not in job


def test_should_run_the_in_freecad_suite_under_a_virtual_display_when_the_steps_are_read():
    # Arrange
    steps = _canary_job()["steps"]

    # Act
    command = _step_starting(steps, "In-FreeCAD suite")["run"]

    # Assert
    # AppRun exports QT_QPA_PLATFORM, so a runner with no display aborts the suite without it.
    assert "xvfb-run" in command


def test_should_grant_read_only_contents_when_the_workflow_token_is_used():
    # Arrange
    workflow = _load(CANARY_WORKFLOW)

    # Act
    permissions = workflow["permissions"]

    # Assert
    assert permissions == {"contents": "read"}
