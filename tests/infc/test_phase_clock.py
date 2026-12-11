"""In-FreeCAD tests for the mutation phase clock (stdlib unittest, AD-24).

Run via ``FreeCADCmd tests/run_tests.py``. A mutation inside ``phase_clock.collect`` records the
four budgeted phases and the recompute; outside it records nothing, and the result envelope and
the audit lines are byte-identical with and without a collector.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path

import FreeCAD as App

from freecad_buddy.adapters.audit_log import AuditSink
from freecad_buddy.usecases import confirm, phase_clock, sketches, transaction
from freecad_buddy.usecases.documents import DocumentRegistry

_REFERENCE_FIXTURE = (
    Path(__file__).resolve().parents[2] / "benchmarks" / "overhead" / "reference.FCStd"
)
_HANDLE = "fcb-doc:phase-clock"
_SUCCESS_PHASES = {"gate_fingerprint", "snapshot", "recompute", "post_verify", "fingerprint_after"}


class _PinnedClockSink(AuditSink):
    """An audit sink whose lines carry one fixed timestamp, so two runs compare byte for byte."""

    def _record(self, event, tool, doc, params):
        record = super()._record(event, tool, doc, params)
        record["ts"] = "2026-12-11T00:00:00+00:00"
        return record


class PhaseClockTest(unittest.TestCase):
    def setUp(self):
        self._posture = confirm.set_auto_approve(True)
        self._dir = tempfile.mkdtemp(prefix="fcb-phase-clock-")

    def tearDown(self):
        confirm.set_auto_approve(self._posture)
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)
        for name in os.listdir(self._dir):
            os.remove(os.path.join(self._dir, name))
        os.rmdir(self._dir)

    def _sketch_on_fresh_document(self, run: str):
        """Create one sketch on a fresh document under a fixed handle; return envelope + lines."""
        registry = DocumentRegistry()
        registry._mint_handle = lambda: _HANDLE
        registry.document_create("phase_clock")
        audit_path = os.path.join(self._dir, f"{run}.jsonl")
        envelope = sketches.sketch_create(
            registry,
            doc=_HANDLE,
            name="Sketch",
            plane="XY",
            audit_sink=_PinnedClockSink(audit_path),
        )
        registry.document_close(_HANDLE)
        with open(audit_path, "rb") as handle:
            return envelope, handle.read()

    def test_should_record_every_success_phase_when_a_mutation_runs_inside_a_collector(self):
        # Arrange
        registry = DocumentRegistry()
        handle = registry.document_create("phase_clock")["structured_content"]["doc"]

        # Act
        with phase_clock.collect() as sample:
            envelope = sketches.sketch_create(registry, doc=handle, name="Sketch", plane="XY")

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(set(sample), _SUCCESS_PHASES)
        self.assertTrue(all(value >= 0.0 for value in sample.values()))

    def test_should_keep_envelope_and_audit_lines_byte_identical_when_a_collector_is_active(self):
        # Arrange
        plain_envelope, plain_lines = self._sketch_on_fresh_document("plain")

        # Act
        with phase_clock.collect() as sample:
            timed_envelope, timed_lines = self._sketch_on_fresh_document("timed")

        # Assert
        self.assertEqual(plain_envelope["status"], "OK", plain_envelope.get("detail"))
        self.assertEqual(set(sample), _SUCCESS_PHASES)
        self.assertEqual(
            json.dumps(plain_envelope, sort_keys=True), json.dumps(timed_envelope, sort_keys=True)
        )
        self.assertEqual(plain_lines.count(b"\n"), 3)
        self.assertEqual(plain_lines, timed_lines)

    def test_should_leave_no_collector_behind_when_a_mutation_runs_outside_one(self):
        # Arrange
        registry = DocumentRegistry()
        handle = registry.document_create("phase_clock")["structured_content"]["doc"]

        # Act
        envelope = sketches.sketch_create(registry, doc=handle, name="Sketch", plane="XY")

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertIsNone(phase_clock._SINK.get())

    def test_should_not_time_the_after_fingerprint_when_the_mutation_rolls_back(self):
        # Arrange
        document = App.newDocument("phase_clock")

        def failing_op(doc):
            doc.addObject("Part::Box", "Box")
            raise RuntimeError("planted op failure")

        # Act
        with phase_clock.collect() as sample:
            _, envelope = transaction.run_mutation(document, "h", "fail", failing_op)

        # Assert
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertIn("snapshot", sample)
        self.assertNotIn("fingerprint_after", sample)


class OverheadReferenceFixtureTest(unittest.TestCase):
    def tearDown(self):
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)

    def test_should_hold_one_body_and_one_link_all_valid_when_the_fixture_recomputes(self):
        # Arrange
        document = App.openDocument(str(_REFERENCE_FIXTURE))

        # Act
        document.recompute()

        # Assert
        type_ids = [obj.TypeId for obj in document.Objects]
        self.assertEqual(type_ids.count("PartDesign::Body"), 1)
        self.assertEqual(type_ids.count("App::Link"), 1)
        self.assertEqual([obj.Name for obj in document.Objects if not obj.isValid()], [])


if __name__ == "__main__":
    unittest.main()
