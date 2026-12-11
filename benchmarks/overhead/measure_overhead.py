"""Bridge overhead measurement (AD-24, validation-harness-design §3.3). Runs with FreeCAD.

Run with the FreeCAD Python, as the headless bridge worker runs (``fcb-py`` in the container,
``python`` with FreeCAD on the path in the conda env)::

    python benchmarks/overhead/measure_overhead.py --run <run-id> --host ci.yml/headless

It refuses unless the fixture's sha256 equals ``fixture_sha256`` in ``budget.yaml``. It opens a
fresh copy of the fixture through ``document_open`` (AD-20), runs one warm-up ``op`` and discards
it (a cold first run fills the fingerprint cache), then runs ``n`` more, each inside a
``phase_clock`` collector. It writes the per-phase samples, in milliseconds, to
``gate-artifacts/g0/<run-id>/overhead/samples.json``, where ``verdict`` and ``ci-check`` read
them.

``--inject-slowdown-ms`` sleeps that long inside every fingerprint the mutation bracket takes
in this process, which on the measured success path is the after-fingerprint. It
exists to prove the budget leg fails on a slower bridge without a change to product code; the
samples record it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
SRC = REPO_ROOT / "src"
for _path in (str(SRC), str(REPO_ROOT)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

_RUN_FLAG = "FREECAD_BUDDY_RUN_OVERHEAD_MEASUREMENT"

from benchmarks.harness import main_guard  # noqa: E402

main_guard.rerun_outside_main(__name__, __file__, _RUN_FLAG)

from benchmarks.harness import overhead  # noqa: E402

_SUPPORTED_OP = "sketch_create"
_BODY = "Body"


class MeasurementError(Exception):
    """The measurement cannot produce samples on the fixed basis."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _inject_slowdown(milliseconds: float) -> None:
    """Make every fingerprint the mutation bracket takes in this process ``milliseconds`` slower.

    That covers its own pre-mutation fingerprint when the gate gave none and the rollback proofs;
    on the measured success path it is the after-fingerprint only.
    """
    from freecad_buddy.usecases import transaction

    real = transaction.fingerprint

    def slow_fingerprint(document):
        time.sleep(milliseconds / 1000.0)
        return real(document)

    transaction.fingerprint = slow_fingerprint


def _one_mutation(registry: object, handle: str, name: str) -> dict[str, float]:
    """Run one ``sketch_create`` on the fixture copy; return its per-phase durations."""
    from freecad_buddy.usecases import phase_clock, sketches

    with phase_clock.collect() as sample:
        envelope = sketches.sketch_create(registry, doc=handle, name=name, plane="XY", body=_BODY)
    if envelope["status"] != "OK":
        raise MeasurementError(f"{name}: {envelope['status']} {envelope.get('detail')}")
    missing = [phase for phase in overhead.RECORDED_PHASES if phase not in sample]
    if missing:
        raise MeasurementError(f"{name}: no duration recorded for {', '.join(missing)}")
    return {phase: round(sample[phase], 3) for phase in overhead.RECORDED_PHASES}


def measure(budget: overhead.Budget, n: int, inject_slowdown_ms: float) -> list[dict[str, float]]:
    """Run the warm-up and ``n`` measured mutations on a fresh fixture copy; return the samples."""
    import FreeCAD

    from freecad_buddy.usecases import confirm
    from freecad_buddy.usecases.documents import DocumentRegistry

    confirm.set_auto_approve(True)
    if inject_slowdown_ms:
        _inject_slowdown(inject_slowdown_ms)
    copy_dir = Path(tempfile.mkdtemp(prefix="fcb-overhead-"))
    copy = copy_dir / Path(budget.fixture).name
    shutil.copyfile(overhead.BENCHMARKS_ROOT / budget.fixture, copy)
    registry = DocumentRegistry()
    handle = registry.document_open(str(copy))["structured_content"]["doc"]
    try:
        _one_mutation(registry, handle, "OverheadWarmup")
        return [_one_mutation(registry, handle, f"OverheadSketch{i:03d}") for i in range(n)]
    finally:
        for name in list(FreeCAD.listDocuments()):
            FreeCAD.closeDocument(name)
        shutil.rmtree(copy_dir, ignore_errors=True)


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="measure_overhead.py")
    parser.add_argument("--run", dest="run_id", required=True, help="G0 run id")
    parser.add_argument("--host", required=True, help="the host label, e.g. ci.yml/headless")
    parser.add_argument("--n", type=int, help="measured mutations (default: the budget's n)")
    parser.add_argument("--inject-slowdown-ms", type=float, default=0.0, help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    budget = overhead.load_budget()
    fixture = overhead.BENCHMARKS_ROOT / budget.fixture
    if budget.op != _SUPPORTED_OP:
        sys.stderr.write(f"measure_overhead: op {budget.op!r} is not {_SUPPORTED_OP!r}\n")
        return 2
    sha = _sha256(fixture)
    if sha != budget.fixture_sha256:
        sys.stderr.write(
            f"measure_overhead: {fixture} sha256 {sha} != budget.yaml fixture_sha256 "
            f"{budget.fixture_sha256}; the fixture, its hash and the budget change together\n"
        )
        return 2

    import FreeCAD

    n = args.n if args.n is not None else budget.n
    try:
        samples = measure(budget, n, args.inject_slowdown_ms)
    except MeasurementError as exc:
        sys.stderr.write(f"measure_overhead: {exc}\n")
        return 1
    out = (
        REPO_ROOT / "benchmarks" / "gate-artifacts" / "g0" / args.run_id / overhead.SAMPLES_RELPATH
    )
    _write_json(
        out,
        {
            "schema": overhead.SAMPLES_SCHEMA,
            "host": args.host,
            "op": budget.op,
            "fixture": budget.fixture,
            "fixture_sha256": sha,
            "inject_slowdown_ms": args.inject_slowdown_ms,
            "freecad_version": ".".join(FreeCAD.Version()[:3]),
            "samples": samples,
        },
    )
    sys.stderr.write(f"measure_overhead: wrote {len(samples)} samples to {out}\n")
    return 0


def _run_requested_in(env: Mapping[str, str]) -> bool:
    """Whether ``env`` carries the explicit measurement opt-in."""
    return env.get(_RUN_FLAG) == "1"


if _run_requested_in(os.environ):
    sys.exit(main(sys.argv[1:]))
