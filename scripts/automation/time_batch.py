"""Time four steps as four single calls against one ``document_batch`` of four steps.

Runs inside FreeCAD, headless. Opens a copy of a document through ``DocumentRegistry`` with
auto-approve on. Each run builds new sketches, two by default, each a ``sketch_create`` and a
``sketch_add_geometry`` (a dimensioned circle), as four single calls or as one batch. The new
objects depend on nothing in the document, so the timing shows the bridge cost of a mutation (gate,
snapshot, recompute, post-verify, commit, fingerprint) per call against once per batch. Single and
batch runs alternate, ``FCB_TIMING_RUNS`` of each, and the report gives each sample, both medians
and their ratio.

Inputs: ``FCB_DRAWER_COPY`` (absolute path of the document copy, never the original) and
``FCB_TIMING_OUT`` (absolute path of the JSON report); optional ``FCB_TIMING_RUNS`` (default 3)
and ``FCB_TIMING_SKETCHES`` (default 2, which makes four steps).
"""

from __future__ import annotations

import json
import os
import statistics
import sys
import time
import traceback
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from freecad_buddy.hosts import tool_catalog  # noqa: E402
from freecad_buddy.usecases import batch, confirm, sketches  # noqa: E402
from freecad_buddy.usecases.documents import DocumentRegistry  # noqa: E402
from freecad_buddy.usecases.fingerprint import fingerprint  # noqa: E402

SKETCHES = int(os.environ.get("FCB_TIMING_SKETCHES", "2"))
CIRCLE = [{"kind": "circle", "center": [0, 0], "radius": {"value": 5.0, "unit": "mm"}}]
CIRCLE_CONSTRAINTS = [
    {"type": "Coincident", "first": 0, "first_pos": 3, "second": -1, "second_pos": 1},
    {"type": "Radius", "first": 0, "value": {"value": 5.0, "unit": "mm"}},
]


def _steps(tag: str) -> list[dict]:
    """``SKETCHES`` sketches, each created and then given a circle: two steps each."""
    steps = []
    for index in range(1, SKETCHES + 1):
        name = f"{tag}{index}"
        steps.append({"tool": "sketch_create", "params": {"name": name, "plane": "XY"}})
        steps.append(
            {
                "tool": "sketch_add_geometry",
                "params": {
                    "sketch": name,
                    "geometry": CIRCLE,
                    "constraints": CIRCLE_CONSTRAINTS,
                },
            }
        )
    return steps


def _single(registry, handle, tag) -> float:
    started = time.perf_counter()
    for step in _steps(tag):
        tool = getattr(sketches, step["tool"])
        envelope = tool(registry, doc=handle, **step["params"])
        if envelope["status"] != "OK":
            raise RuntimeError(f"{step['tool']} failed: {envelope['detail']}")
    return time.perf_counter() - started


def _batched(registry, handle, tag) -> float:
    started = time.perf_counter()
    envelope = batch.document_batch(
        registry,
        tool_catalog.step_op_table(),
        tool_catalog._step_schemas(),
        doc=handle,
        steps=_steps(tag),
    )
    seconds = time.perf_counter() - started
    if envelope["status"] != "OK":
        raise RuntimeError(f"batch failed: {envelope['detail']}")
    return seconds


def main(copy: str, runs: int) -> dict:
    report: dict = {"document": copy, "steps": 2 * SKETCHES, "runs": runs}
    previous = confirm.set_auto_approve(True)
    registry = DocumentRegistry()
    try:
        handle = registry.document_open(copy)["structured_content"]["doc"]
        document = registry.with_document(handle, lambda _h, d: d)
        report["objects"] = len(document.Objects)
        # One untimed pass fills the fingerprint cache, as the agent's earlier calls would.
        fingerprint(document)
        singles, batches = [], []
        for run in range(runs):
            singles.append(_single(registry, handle, f"S{run}x"))
            batches.append(_batched(registry, handle, f"B{run}x"))
        report["single_seconds"], report["batch_seconds"] = singles, batches
        report["median_single_seconds"] = statistics.median(singles)
        report["median_batch_seconds"] = statistics.median(batches)
        report["ratio"] = report["median_single_seconds"] / report["median_batch_seconds"]
        # What a batch of N steps must stay close to: one single call.
        steps = 2 * SKETCHES
        report["median_single_call_seconds"] = report["median_single_seconds"] / steps
        report["batch_over_one_call"] = (
            report["median_batch_seconds"] / report["median_single_call_seconds"]
        )
    except Exception:  # noqa: BLE001 - the report must name the failure
        report["error"] = traceback.format_exc()
    finally:
        confirm.set_auto_approve(previous)
    return report


_copy = os.environ.get("FCB_DRAWER_COPY", "")
_out = os.environ.get("FCB_TIMING_OUT", "")
if not os.path.isfile(_copy) or not _out or not os.path.isdir(os.path.dirname(_out)):
    print(
        "FCB_DRAWER_COPY and FCB_TIMING_OUT must name an existing file and directory",
        file=sys.stderr,
    )
    sys.exit(1)
_report = main(_copy, int(os.environ.get("FCB_TIMING_RUNS", "3")))
Path(_out).write_text(json.dumps(_report, indent=2), encoding="utf-8")
print(json.dumps(_report, indent=2), file=sys.stderr)
sys.exit(1 if "error" in _report else 0)
