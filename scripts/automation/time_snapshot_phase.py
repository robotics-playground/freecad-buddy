"""Time the bridge phases of one mutation on a copy of a large document.

Runs inside FreeCAD (``freecadcmd``), in the ``fcb-desktop`` container. It imports ``freecad_buddy``
from the working tree, so no image rebuild is needed to measure a source change.

Phases (``FCB_TIMING_PHASES``, comma-separated, default both):

- ``sketch_create``: the whole ``sketch_create`` tool call through ``run_mutation`` (gate
  fingerprint, snapshot, op, recompute, post-verify, commit, after-fingerprint). Each sample also
  reports ``snapshot``, the time the production snapshot ``saveCopy`` took inside that call.
  After each sample the document is fingerprinted, untimed, so the next call starts with a warm
  fingerprint cache as in an agent loop. The empty sketches stay in the copy. The first call is
  ``cold`` and is kept out of the statistics.
- ``snapshot_restore``: ``FreeCAD.openDocument`` on a snapshot, the read of a forced rollback, for
  a file written with the stock settings (ASCII BRep, level 7) and one written with
  ``snapshot_save_settings`` (binary BRep, level 1). Reports ``stock`` and ``snapshot`` summaries.
- ``savecopy_operator``: a plain ``saveCopy`` with the operator's Document settings, the control for
  what ``document_save`` costs.

Inputs (environment): ``FCB_DRAWER_COPY`` document copy path, ``FCB_TIMING_OUT`` JSON report path,
``FCB_TIMING_N`` samples per phase (default 5), ``FCB_SNAPSHOT_LEVEL`` optional override of the
snapshot zip level, ``FCB_COMMIT`` and ``FCB_IMAGE_ID`` recorded in the
report (the host reads them from git and ``docker inspect``).

Run::

    docker exec -u cua -e FCB_DRAWER_COPY=/repo/tests/uat/run/<run>/copy.FCStd \
        -e FCB_TIMING_OUT=/repo/tests/uat/run/<run>/report.json -e FCB_COMMIT=<sha> \
        -e FCB_IMAGE_ID=<id> fcb-desktop sh -c 'cd /tmp && PYTHONPATH=/opt/fcb-site \
        FREECAD_USER_HOME=/tmp/bench-home FREECAD_BUDDY_WORKDIR=/tmp/bench-work \
        /opt/freecad/AppRun freecadcmd -u /tmp/user.cfg -s /tmp/system.cfg \
        /repo/scripts/automation/time_snapshot_phase.py'

The report holds, per phase, ``n``, ``mean``, ``median``, ``min``, ``max`` and the samples in
seconds. The document copy is never saved.
"""

from __future__ import annotations

import contextlib
import json
import os
import statistics
import sys
import time
import traceback
from pathlib import Path
from typing import NoReturn

SRC = Path(__file__).resolve().parents[2] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import FreeCAD  # noqa: E402

from freecad_buddy.usecases import confirm, shim, sketches  # noqa: E402
from freecad_buddy.usecases.documents import DocumentRegistry  # noqa: E402
from freecad_buddy.usecases.fingerprint import fingerprint  # noqa: E402
from freecad_buddy.usecases.transaction import (  # noqa: E402
    _delete_snapshot,
    temp_snapshot_path,
)

ALL_PHASES = ("sketch_create", "savecopy_operator", "snapshot_restore")


class _TimedSaveCopy:
    """A document that records how long each ``saveCopy`` call takes and forwards everything."""

    def __init__(self, real):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "save_copy_seconds", [])

    def __getattr__(self, name):
        return getattr(self._real, name)

    def __setattr__(self, name, value):
        setattr(self._real, name, value)

    def saveCopy(self, path):  # noqa: N802 - FreeCAD's name
        started = time.perf_counter()
        try:
            return self._real.saveCopy(path)
        finally:
            self.save_copy_seconds.append(time.perf_counter() - started)


def _summary(samples: list[float]) -> dict:
    return {
        "n": len(samples),
        "mean": statistics.fmean(samples),
        "median": statistics.median(samples),
        "min": min(samples),
        "max": max(samples),
        "samples": samples,
    }


def _sketch_create_phase(registry, handle, runs: int) -> dict:
    real = registry.with_document(handle, lambda _h, d: d)
    timed = _TimedSaveCopy(real)
    registry.rebind(handle, timed)
    tool_seconds: list[float] = []
    try:
        for index in range(runs + 1):
            started = time.perf_counter()
            envelope = sketches.sketch_create(
                registry, doc=handle, name=f"timing_sketch_{index}", plane="XY"
            )
            elapsed = time.perf_counter() - started
            if envelope["status"] != "OK":
                raise RuntimeError(f"sketch_create failed: {envelope['detail']}")
            tool_seconds.append(elapsed)
            fingerprint(real)
    finally:
        registry.rebind(handle, real)
    snapshot_seconds = timed.save_copy_seconds
    if len(snapshot_seconds) != len(tool_seconds):
        raise RuntimeError(
            f"{len(snapshot_seconds)} snapshots timed for {len(tool_seconds)} calls: "
            "a rollback replaced the timed document"
        )
    return {
        "cold": {"tool": tool_seconds[0], "snapshot": snapshot_seconds[0]},
        "tool": _summary(tool_seconds[1:]),
        "snapshot": _summary(snapshot_seconds[1:]),
    }


def _savecopy_operator_phase(registry, handle, runs: int) -> dict:
    document = registry.with_document(handle, lambda _h, d: d)
    seconds = []
    for _ in range(runs):
        path = temp_snapshot_path(document)
        started = time.perf_counter()
        document.saveCopy(path)
        seconds.append(time.perf_counter() - started)
        size = os.path.getsize(path)
        _delete_snapshot(path)
    result = _summary(seconds)
    result["file_bytes"] = size
    return result


def _snapshot_restore_phase(registry, handle, runs: int) -> dict:
    document = registry.with_document(handle, lambda _h, d: d)
    result = {}
    for label, settings in (
        ("stock", contextlib.nullcontext),
        ("snapshot", shim.snapshot_save_settings),
    ):
        seconds = []
        for _ in range(runs):
            path = temp_snapshot_path(document)
            with settings():
                document.saveCopy(path)
            started = time.perf_counter()
            reopened = FreeCAD.openDocument(path)
            seconds.append(time.perf_counter() - started)
            FreeCAD.closeDocument(reopened.Name)
            result.setdefault("file_bytes", {})[label] = os.path.getsize(path)
            _delete_snapshot(path)
        result[label] = _summary(seconds)
    return result


def _refuse(message: str) -> NoReturn:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def _inputs() -> tuple[str, Path, int, tuple[str, ...]]:
    copy = os.environ.get("FCB_DRAWER_COPY", "")
    out = os.environ.get("FCB_TIMING_OUT", "")
    if not os.path.isfile(copy):
        _refuse(f"FCB_DRAWER_COPY must name an existing document copy, got {copy!r}")
    if not out or not os.path.isdir(os.path.dirname(out)):
        _refuse(f"FCB_TIMING_OUT must name a file in an existing directory, got {out!r}")
    try:
        runs = int(os.environ.get("FCB_TIMING_N", "5"))
    except ValueError:
        _refuse("FCB_TIMING_N must be an integer")
    if runs < 1:
        _refuse("FCB_TIMING_N must be at least 1")
    phases = tuple(os.environ.get("FCB_TIMING_PHASES", ",".join(ALL_PHASES)).split(","))
    unknown = [phase for phase in phases if phase not in ALL_PHASES]
    if unknown:
        _refuse(f"unknown phases {unknown}; known: {list(ALL_PHASES)}")
    return copy, Path(out), runs, phases


def main(copy: str, runs: int, phases: tuple[str, ...]) -> dict:
    report: dict = {
        "document": copy,
        "freecad": ".".join(FreeCAD.Version()[:3]),
        "commit": os.environ.get("FCB_COMMIT", ""),
        "image_id": os.environ.get("FCB_IMAGE_ID", ""),
        "mode": "gui" if FreeCAD.GuiUp else "headless",
    }
    level = os.environ.get("FCB_SNAPSHOT_LEVEL")
    if level is not None and hasattr(shim, "SNAPSHOT_COMPRESSION_LEVEL"):
        shim.SNAPSHOT_COMPRESSION_LEVEL = int(level)
        report["snapshot_level"] = int(level)
    previous = confirm.set_auto_approve(True)
    registry = DocumentRegistry()
    try:
        handle = registry.document_open(copy)["structured_content"]["doc"]
        report["objects"] = len(registry.with_document(handle, lambda _h, d: d).Objects)
        runners = {
            "sketch_create": _sketch_create_phase,
            "savecopy_operator": _savecopy_operator_phase,
            "snapshot_restore": _snapshot_restore_phase,
        }
        report["phases"] = {phase: runners[phase](registry, handle, runs) for phase in phases}
    except Exception:  # noqa: BLE001 - the report must name the failure in either host
        report["error"] = traceback.format_exc()
    finally:
        confirm.set_auto_approve(previous)
    return report


_copy, _out, _runs, _phases = _inputs()
_report = main(_copy, _runs, _phases)
_out.write_text(json.dumps(_report, indent=2), encoding="utf-8")
print(json.dumps(_report, indent=2), file=sys.stderr)
if "error" in _report:
    sys.exit(1)
