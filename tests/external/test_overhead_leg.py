"""Bridge overhead budget leg (e): budget file, banner, verdict and ``ci-check`` (no FreeCAD).

Every run directory, budget file and registry is redirected into ``tmp_path`` so no test writes
under ``benchmarks/``.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
BENCHMARKS = REPO_ROOT / "benchmarks"
sys.path.insert(0, str(REPO_ROOT))

from benchmarks import runner  # noqa: E402
from benchmarks.harness import overhead  # noqa: E402
from benchmarks.harness.report_build import evidence_report  # noqa: E402
from benchmarks.harness.verdict import compute_verdict  # noqa: E402

RUN_ID = "ci-test"
HOST = "ci.yml/headless"
FIXTURE_SHA = "f" * 64
SAMPLE = {
    "gate_fingerprint": 4.0,
    "snapshot": 3.0,
    "fingerprint_after": 2.0,
    "post_verify": 1.0,
    "recompute": 50.0,
}


def _budget(budget_ms: float | None = 20.0, n: int = 3) -> overhead.Budget:
    return overhead.Budget(
        budget_ms=budget_ms,
        fixture="overhead/reference.FCStd",
        fixture_sha256=FIXTURE_SHA,
        host=HOST,
        op="sketch_create",
        n=n,
    )


def _budget_text(budget: overhead.Budget) -> str:
    budget_ms = "null" if budget.budget_ms is None else budget.budget_ms
    return (
        f"budget_ms: {budget_ms}\n"
        f"fixture: {budget.fixture}\n"
        f'fixture_sha256: "{budget.fixture_sha256}"\n'
        f"host: {budget.host}\n"
        f"op: {budget.op}\n"
        f"n: {budget.n}\n"
    )


def _write_samples(run_dir: Path, samples: list[dict], **fields) -> Path:
    data = {
        "schema": overhead.SAMPLES_SCHEMA,
        "host": HOST,
        "op": "sketch_create",
        "fixture": "overhead/reference.FCStd",
        "fixture_sha256": FIXTURE_SHA,
        "inject_slowdown_ms": 0.0,
        "samples": samples,
        **fields,
    }
    path = run_dir / overhead.SAMPLES_RELPATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _slowed(milliseconds: float) -> dict:
    return {**SAMPLE, "fingerprint_after": SAMPLE["fingerprint_after"] + milliseconds}


def _arrange_ci_check(tmp_path, monkeypatch, budget: overhead.Budget) -> Path:
    """A run dir with a passing G0.4 report, a current registry and ``budget`` as budget.yaml."""
    run_dir = tmp_path / "run"
    (run_dir / "reports").mkdir(parents=True)
    report = evidence_report(
        "G0.4",
        [
            {
                "id": "G0.4",
                "measured": True,
                "expected": True,
                "passed": True,
                "detail": {"code": "ok", "message": "-"},
            }
        ],
    )
    (run_dir / "reports" / "G0.4.json").write_text(json.dumps(report), encoding="utf-8")
    monkeypatch.setattr(runner, "_run_dir", lambda _gate, _run_id: run_dir)
    registry = {
        name: {
            "validator_sha": runner._validator_src_hasher(name),
            "last_run": {"sensitivity": 1.0, "false_alarm": 0.0},
        }
        for name in ("verify_shape", "verify_export_step")
    }
    registry_path = tmp_path / "validators.yaml"
    registry_path.write_text(yaml.safe_dump(registry), encoding="utf-8")
    monkeypatch.setattr(runner, "_REGISTRY_YAML", registry_path)
    budget_path = tmp_path / "budget.yaml"
    budget_path.write_text(_budget_text(budget), encoding="utf-8")
    monkeypatch.setattr(runner, "_BUDGET_YAML", budget_path)
    return run_dir


def test_should_report_medians_and_n_and_pass_when_the_budget_is_not_fixed(tmp_path):
    # Arrange
    _write_samples(tmp_path, [SAMPLE, SAMPLE, _slowed(100.0)])

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=None), tmp_path)

    # Assert
    assert outcome.failure is None
    assert outcome.banner[0] == (
        "Bridge overhead: median 10.0 ms/mutation, n=3 (report-only: budget not fixed; "
        "host ci.yml/headless; fixture reference.FCStd)"
    )
    assert outcome.banner[1] == (
        "  gate fingerprint 4.0 ms | snapshot 3.0 ms | fingerprint after 2.0 ms | "
        "post-verify 1.0 ms | recompute (not counted) 50.0 ms"
    )


def test_should_pass_showing_the_budget_when_the_median_sum_is_within_it(tmp_path):
    # Arrange
    _write_samples(tmp_path, [SAMPLE, SAMPLE, _slowed(100.0)])

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=10.0), tmp_path)

    # Assert
    assert outcome.failure is None
    assert "(budget 10.0 ms; host ci.yml/headless" in outcome.banner[0]


def test_should_never_count_recompute_when_it_dominates_the_mutation(tmp_path):
    # Arrange
    _write_samples(tmp_path, [{**SAMPLE, "recompute": 10_000.0}] * 3)

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=10.0), tmp_path)

    # Assert
    assert outcome.failure is None


def test_should_fail_naming_the_median_when_an_injected_slowdown_exceeds_the_budget(tmp_path):
    # Arrange
    _write_samples(tmp_path, [_slowed(25.0)] * 3, inject_slowdown_ms=25.0)

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0), tmp_path)

    # Assert
    assert outcome.failure == "bridge overhead median 35.0 ms/mutation > budget 20.0 ms (n=3)"
    assert "injected slowdown 25.0 ms" in outcome.banner[0]


@pytest.mark.parametrize(
    ("field", "value"),
    [("host", "fcb-desktop"), ("host", HOST + " "), ("fixture_sha256", "0" * 64)],
)
def test_should_report_only_when_the_samples_come_from_another_basis(tmp_path, field, value):
    # Arrange
    _write_samples(tmp_path, [_slowed(1_000.0)] * 3, **{field: value})

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0), tmp_path)

    # Assert
    assert outcome.failure is None
    assert f"report-only: basis mismatch ({field} {value!r} !=" in outcome.banner[0]


def test_should_fail_naming_the_op_when_a_fixed_budget_meets_samples_of_another_op(tmp_path):
    # Arrange
    _write_samples(tmp_path, [_slowed(1_000.0)] * 3, op="feature_pad")

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0), tmp_path)

    # Assert
    assert outcome.failure == (
        "bridge overhead samples measure op 'feature_pad', not 'sketch_create'"
    )


_MISSING = object()


@pytest.mark.parametrize("field", ["host", "op", "fixture_sha256"])
@pytest.mark.parametrize("value", [_MISSING, None, "", 7], ids=["missing", "null", "empty", "int"])
def test_should_fail_as_missing_evidence_when_a_fixed_budget_meets_a_bad_basis_field(
    tmp_path, field, value
):
    # Arrange
    path = _write_samples(tmp_path, [_slowed(1_000.0)] * 3)
    data = json.loads(path.read_text(encoding="utf-8"))
    if value is _MISSING:
        del data[field]
    else:
        data[field] = value
    path.write_text(json.dumps(data), encoding="utf-8")

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0), tmp_path)

    # Assert
    assert outcome.failure == (
        f"bridge overhead evidence missing: samples at {path} carry no {field}"
    )


def test_should_report_only_when_a_null_budget_meets_a_missing_basis_field(tmp_path):
    # Arrange
    path = _write_samples(tmp_path, [SAMPLE] * 3)
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["host"]
    path.write_text(json.dumps(data), encoding="utf-8")

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=None), tmp_path)

    # Assert
    assert outcome.failure is None
    assert f"samples at {path} carry no host" in outcome.banner[0]


def test_should_name_the_samples_fixture_when_the_banner_reports_a_basis_mismatch(tmp_path):
    # Arrange
    _write_samples(tmp_path, [SAMPLE] * 3, fixture="overhead/other.FCStd", fixture_sha256="0" * 64)

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0), tmp_path)

    # Assert
    assert "; fixture other.FCStd)" in outcome.banner[0]


def test_should_fail_naming_the_path_when_the_budget_is_fixed_and_samples_are_missing(tmp_path):
    # Arrange
    expected_path = tmp_path / overhead.SAMPLES_RELPATH

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0), tmp_path)

    # Assert
    assert outcome.failure == f"bridge overhead evidence missing: no samples at {expected_path}"


def test_should_report_no_samples_when_the_budget_is_null_and_samples_are_missing(tmp_path):
    # Arrange
    budget = _budget(budget_ms=None)

    # Act
    outcome = overhead.evaluate(budget, tmp_path)

    # Assert
    assert outcome.failure is None
    assert outcome.banner[0].startswith("Bridge overhead: no samples at ")
    assert outcome.banner[0].endswith("(report-only: budget not fixed)")


@pytest.mark.parametrize(
    "samples_text",
    [
        "{not json",
        json.dumps({"schema": "other/1", "samples": [SAMPLE]}),
        json.dumps({"schema": overhead.SAMPLES_SCHEMA, "samples": []}),
        json.dumps({"schema": overhead.SAMPLES_SCHEMA, "samples": [{**SAMPLE, "snapshot": None}]}),
        json.dumps({"schema": overhead.SAMPLES_SCHEMA, "samples": [{**SAMPLE, "snapshot": True}]}),
        json.dumps({"schema": overhead.SAMPLES_SCHEMA, "samples": [{**SAMPLE, "snapshot": -1}]}),
    ],
    ids=["unparseable", "wrong-schema", "empty", "null-phase", "bool-phase", "negative-phase"],
)
def test_should_fail_when_the_budget_is_fixed_and_the_samples_are_malformed(tmp_path, samples_text):
    # Arrange
    path = tmp_path / overhead.SAMPLES_RELPATH
    path.parent.mkdir(parents=True)
    path.write_text(samples_text, encoding="utf-8")

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0), tmp_path)

    # Assert
    assert outcome.failure is not None
    assert str(path) in outcome.failure


def test_should_fail_when_the_sample_count_differs_from_the_budget_n(tmp_path):
    # Arrange
    _write_samples(tmp_path, [SAMPLE, SAMPLE])

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=20.0, n=3), tmp_path)

    # Assert
    assert outcome.failure == "bridge overhead n=2 differs from the budget's n=3"


def test_should_take_the_median_of_the_per_mutation_sums_when_phases_peak_apart(tmp_path):
    # Arrange
    samples = [
        {**SAMPLE, "gate_fingerprint": 0.0, "snapshot": 0.0, "fingerprint_after": 0.0},
        {**SAMPLE, "gate_fingerprint": 30.0, "snapshot": 0.0, "fingerprint_after": 0.0},
        {**SAMPLE, "gate_fingerprint": 0.0, "snapshot": 30.0, "fingerprint_after": 30.0},
    ]
    _write_samples(tmp_path, samples)

    # Act
    outcome = overhead.evaluate(_budget(budget_ms=None), tmp_path)

    # Assert
    assert "median 31.0 ms/mutation" in outcome.banner[0]


def test_should_pass_the_leg_with_n_in_the_banner_when_it_reads_what_the_measurement_wrote(
    tmp_path, monkeypatch
):
    # Arrange
    spec = importlib.util.spec_from_file_location(
        "measure_overhead_under_test", BENCHMARKS / "overhead" / "measure_overhead.py"
    )
    measure_overhead = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(measure_overhead)
    benchmarks_root = tmp_path / "benchmarks"
    fixture = benchmarks_root / "overhead" / "reference.FCStd"
    fixture.parent.mkdir(parents=True)
    fixture.write_bytes(b"synthetic fixture bytes")
    budget = overhead.Budget(
        budget_ms=20.0,
        fixture="overhead/reference.FCStd",
        fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),
        host=HOST,
        op="sketch_create",
        n=3,
    )
    budget_path = benchmarks_root / "overhead" / "budget.yaml"
    budget_path.write_text(_budget_text(budget), encoding="utf-8")
    real_load_budget = overhead.load_budget
    monkeypatch.setattr(overhead, "load_budget", lambda: real_load_budget(budget_path))
    monkeypatch.setattr(overhead, "BENCHMARKS_ROOT", benchmarks_root)
    monkeypatch.setattr(measure_overhead, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(measure_overhead, "measure", lambda _budget, n, _slow: [SAMPLE] * n)
    monkeypatch.setitem(
        sys.modules, "FreeCAD", types.SimpleNamespace(Version=lambda: ["26", "3", "0"])
    )

    # Act
    code = measure_overhead.main(["--run", RUN_ID, "--host", HOST])

    # Assert
    outcome = overhead.evaluate(budget, benchmarks_root / "gate-artifacts" / "g0" / RUN_ID)
    assert code == 0
    assert outcome.failure is None
    assert outcome.banner[0] == (
        "Bridge overhead: median 10.0 ms/mutation, n=3 (budget 20.0 ms; host ci.yml/headless; "
        "fixture reference.FCStd)"
    )


def test_should_measure_on_the_budget_host_label_when_ci_runs_the_overhead_step():
    # Arrange
    workflow = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text("utf-8"))
    budget = overhead.load_budget()

    # Act
    commands = [
        step["run"]
        for step in workflow["jobs"]["headless"]["steps"]
        if "measure_overhead.py" in step.get("run", "")
    ]

    # Assert
    assert len(commands) == 1
    assert f"--host {budget.host}'" in commands[0]


def test_should_parse_the_committed_budget_whose_hash_is_the_committed_fixture():
    # Arrange
    budget_text = overhead.BUDGET_PATH.read_text(encoding="utf-8")

    # Act
    budget = overhead.parse_budget(budget_text)

    # Assert
    fixture = BENCHMARKS / budget.fixture
    assert hashlib.sha256(fixture.read_bytes()).hexdigest() == budget.fixture_sha256
    assert fixture.stat().st_size < 1_000_000
    assert (budget.host, budget.op) == (HOST, "sketch_create")


def test_should_refuse_with_exit_2_and_write_nothing_when_the_fixture_hash_differs(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    sys.path.insert(0, str(BENCHMARKS / "overhead"))
    import measure_overhead

    monkeypatch.setattr(measure_overhead.overhead, "load_budget", lambda: _budget())
    monkeypatch.setattr(measure_overhead, "REPO_ROOT", tmp_path)

    # Act
    code = measure_overhead.main(["--run", RUN_ID, "--host", HOST])

    # Assert
    assert code == 2
    assert f"!= budget.yaml fixture_sha256 {FIXTURE_SHA}" in capsys.readouterr().err
    assert not (tmp_path / "benchmarks").exists()


@pytest.mark.parametrize(
    "line",
    ["budget_ms: 0", "budget_ms: -5", "budget_ms: fast", "budget_ms: true", "n: 0", "n: 2.5"],
)
def test_should_refuse_a_budget_when_a_number_field_is_invalid(line):
    # Arrange
    key = line.split(":")[0]
    lines = [entry for entry in _budget_text(_budget()).splitlines() if not entry.startswith(key)]
    text = "\n".join([*lines, line])

    # Act
    act = lambda: overhead.parse_budget(text)  # noqa: E731

    # Assert
    with pytest.raises(overhead.BudgetError):
        act()


@pytest.mark.parametrize(
    ("line", "message"),
    [("budget-ms: 15", "unknown key 'budget-ms'"), ("budget_ms: 15", "repeated key 'budget_ms'")],
    ids=["unknown-key", "repeated-key"],
)
def test_should_refuse_a_budget_when_an_extra_line_could_hide_the_budget(line, message):
    # Arrange
    text = _budget_text(_budget(budget_ms=None)) + line + "\n"

    # Act
    act = lambda: overhead.parse_budget(text)  # noqa: E731

    # Assert
    with pytest.raises(overhead.BudgetError, match=message):
        act()


def test_should_refuse_a_budget_when_a_field_is_missing():
    # Arrange
    text = _budget_text(_budget()).replace("host: ci.yml/headless\n", "")

    # Act
    act = lambda: overhead.parse_budget(text)  # noqa: E731

    # Assert
    with pytest.raises(overhead.BudgetError, match="missing host"):
        act()


def test_should_add_a_leg_e_failure_and_banner_when_the_verdict_gets_a_budget(tmp_path):
    # Arrange
    report = evidence_report(
        "G0.4",
        [{"id": "G0.4", "measured": 1, "expected": 1, "passed": True, "detail": {"code": "ok"}}],
    )
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "G0.4.json").write_text(json.dumps(report), encoding="utf-8")
    gate_def = {"criteria": [{"id": "G0.4", "cited_validators": []}], "required_tokens": []}
    _write_samples(tmp_path, [_slowed(25.0)] * 3)

    # Act
    result = compute_verdict(tmp_path, gate_def, {}, lambda _name: "", _budget(budget_ms=20.0))

    # Assert
    assert not result.passed
    assert result.failures == [
        "leg-e: bridge overhead median 35.0 ms/mutation > budget 20.0 ms (n=3)"
    ]
    assert result.banner[0].startswith("Bridge overhead: median 35.0 ms/mutation, n=3")


def test_should_print_the_banner_with_n_and_pass_when_ci_check_runs_report_only(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    run_dir = _arrange_ci_check(tmp_path, monkeypatch, _budget(budget_ms=None))
    _write_samples(run_dir, [SAMPLE] * 3)

    # Act
    code = runner.main(["ci-check", "G0", "--run", RUN_ID])

    # Assert
    out = capsys.readouterr().out
    assert code == 0
    assert "  Bridge overhead: median 10.0 ms/mutation, n=3 (report-only" in out
    assert "gate G0 ci-check: PASS" in out


def test_should_exit_1_with_a_leg_e_failure_when_ci_check_meets_an_injected_slowdown(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    run_dir = _arrange_ci_check(tmp_path, monkeypatch, _budget(budget_ms=20.0))
    _write_samples(run_dir, [_slowed(25.0)] * 3, inject_slowdown_ms=25.0)

    # Act
    code = runner.main(["ci-check", "G0", "--run", RUN_ID])

    # Assert
    out = capsys.readouterr().out
    assert code == 1
    assert "FAILURE leg-e: bridge overhead median 35.0 ms/mutation > budget 20.0 ms" in out


def test_should_exit_1_when_ci_check_has_a_fixed_budget_and_no_samples(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    _arrange_ci_check(tmp_path, monkeypatch, _budget(budget_ms=20.0))

    # Act
    code = runner.main(["ci-check", "G0", "--run", RUN_ID])

    # Assert
    assert code == 1
    assert "FAILURE leg-e: bridge overhead evidence missing: no samples at" in (
        capsys.readouterr().out
    )


@pytest.mark.parametrize(
    "budget_bytes", [b"budget_ms: soon\n", b"budget_ms: \xff\n"], ids=["bad-value", "not-utf-8"]
)
def test_should_exit_2_when_ci_check_reads_a_malformed_budget(tmp_path, monkeypatch, budget_bytes):
    # Arrange
    _arrange_ci_check(tmp_path, monkeypatch, _budget())
    (tmp_path / "budget.yaml").write_bytes(budget_bytes)

    # Act
    code = runner.main(["ci-check", "G0", "--run", RUN_ID])

    # Assert
    assert code == 2
