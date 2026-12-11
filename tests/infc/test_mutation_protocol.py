"""In-FreeCAD tests for the mutation protocol and the TNP guard (stdlib unittest).

Run via ``FreeCADCmd tests/run_tests.py``. Covers the commit path, the post-verify failure path,
an op that raises, the forced hash-mismatch that escalates to the snapshot restore, the
``UNSUPPORTED`` capability gate, snapshot cleanup, and that no transaction is left open. Expected
values are analytic (hand-computed box geometry, the pre-mutation fingerprint the wrapper itself
captured before the op ran), never captured from a verify tool.
"""

import copy
import glob
import hashlib
import os
import unittest
import zipfile

import FreeCAD as App
import Part
import Sketcher

from freecad_buddy.contracts import fingerprints_equal, massprops_equal
from freecad_buddy.usecases import confirm, shim, tnp_guard, transaction, verify
from freecad_buddy.usecases import fingerprint as fingerprint_module
from freecad_buddy.usecases.documents import DocumentRegistry, ValidationError, temp_dir
from freecad_buddy.usecases.fingerprint import fingerprint
from infc.rollback_plant import abort_proof_mismatch, abort_restores_nothing

BOX_L = 10.0
BOX_W = 20.0
BOX_H = 30.0
CYL_R = 5.0
CYL_H = 20.0

# Snapshots live in the session workdir, not the OS temp directory (AD-25). Globbing the OS temp
# directory here would now match nothing and this leak check would pass without measuring.
_SNAPSHOT_GLOB = os.path.join(temp_dir(), "FCB_TMP_snap_*")


def _snapshot_leftovers():
    """Every reserved-prefix snapshot directory currently on disk."""
    return sorted(glob.glob(_SNAPSHOT_GLOB))


class _MutationFixture(unittest.TestCase):
    def setUp(self):
        for path in _snapshot_leftovers():
            for name in os.listdir(path):
                os.remove(os.path.join(path, name))
            os.rmdir(path)
        self.registry = DocumentRegistry()
        created = self.registry.document_create("mutation_protocol")
        self.handle = created["structured_content"]["doc"]
        _, self.document = self.registry.with_document(self.handle, lambda h, d: (h, d))
        self._add_box()

    def tearDown(self):
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)

    def _add_box(self):
        box = self.document.addObject("Part::Box", "Box")
        box.Length = BOX_L
        box.Width = BOX_W
        box.Height = BOX_H
        self.document.recompute()
        return box

    def _add_padded_body(self, pad=True):
        """A Body holding a fully constrained 20x30 sketch, padded 10 mm unless ``pad`` is off."""
        body = self.document.addObject("PartDesign::Body", "Body")
        sketch = self.document.addObject("Sketcher::SketchObject", "Profile")
        body.addObject(sketch)
        corners = [(0, 0), (20, 0), (20, 30), (0, 30)]
        for index in range(4):
            start = corners[index]
            end = corners[(index + 1) % 4]
            sketch.addGeometry(Part.LineSegment(App.Vector(*start, 0), App.Vector(*end, 0)), False)
        for index in range(4):
            sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, (index + 1) % 4, 1))
        for index in (0, 2):
            sketch.addConstraint(Sketcher.Constraint("Horizontal", index))
        for index in (1, 3):
            sketch.addConstraint(Sketcher.Constraint("Vertical", index))
        sketch.addConstraint(Sketcher.Constraint("DistanceX", -1, 1, 0, 1, 0))
        sketch.addConstraint(Sketcher.Constraint("DistanceY", -1, 1, 0, 1, 0))
        sketch.addConstraint(Sketcher.Constraint("DistanceX", 0, 1, 0, 2, 20))
        sketch.addConstraint(Sketcher.Constraint("DistanceY", 1, 1, 1, 2, 30))
        if not pad:
            self.document.recompute()
            return
        pad = self.document.addObject("PartDesign::Pad", "Pad")
        body.addObject(pad)
        pad.Profile = sketch
        pad.Length = 10
        self.document.recompute()
        self.assertTrue(pad.isValid())

    def _run(self, label, op, document=None):
        return transaction.run_mutation(document or self.document, self.handle, label, op)


def _add_cylinder(document):
    """A well-formed op: add a valid cylinder and report it as touched."""
    cylinder = document.addObject("Part::Cylinder", "Cyl")
    cylinder.Radius = CYL_R
    cylinder.Height = CYL_H
    return ["Cyl"]


def _raise_after_add(document):
    """An op that adds an object then raises, leaving the transaction to the wrapper."""
    document.addObject("Part::Sphere", "Sph")
    raise RuntimeError("planted op failure")


def _add_then_fail(document):
    """The op of the #6031 pattern, where the abort leaves the document unlike its pre-state.

    FreeCAD 26.3 cannot switch undo off (``Document.UndoMode`` always reads 1 and a write is a
    no-op, ``DocumentPyImp.cpp:975-983``), so the abort always restores this op. The tests that
    need the abort to fail run it under ``abort_proof_mismatch``.
    """
    document.addObject("Part::Sphere", "Sph6031")
    raise RuntimeError("planted #6031 rollback-boundary failure")


class CommitPathTest(_MutationFixture):
    def test_passing_op_commits_and_reports_both_fingerprints(self):
        before = fingerprint(self.document)
        _, envelope = self._run("add cylinder", _add_cylinder)

        self.assertEqual(envelope["status"], "OK")
        self.assertIsNone(envelope["detail"])
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(block["schema"], "fcb.mutation/2")
        self.assertEqual(
            block["fingerprint_before"],
            {"digest": before["digest"], "serializer": before["serializer"]},
        )
        self.assertNotEqual(block["fingerprint_after"]["digest"], before["digest"])
        self.assertEqual(sorted(block["fingerprint_after"]), ["digest", "serializer"])
        for field in ("transaction_id", "verify_verdict", "params_digest", "snapshot_path"):
            self.assertNotIn(field, block)
        self.assertFalse(block["rolled_back"])
        self.assertIsNone(block["rollback_proven"])
        self.assertTrue(block["post_verify"]["passed"])
        self.assertIsNone(block["post_verify"]["explanation"])

    def test_should_list_the_new_pad_and_the_body_it_changed_when_a_pad_commits(self):
        # Arrange
        self._add_padded_body(pad=False)

        def _pad(document):
            pad = document.addObject("PartDesign::Pad", "Pad")
            document.getObject("Body").addObject(pad)
            pad.Profile = document.getObject("Profile")
            pad.Length = 10
            return ["Pad"]

        # Act
        _, envelope = self._run("pad the profile", _pad)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope["detail"])
        changed = envelope["structured_content"]["mutation"]["changed"]
        self.assertEqual([entry["name"] for entry in changed], ["Body", "Pad"])
        for entry in changed:
            self.assertEqual(sorted(entry), ["area", "com", "name", "volume"])
            self.assertAlmostEqual(entry["volume"], 20 * 30 * 10, places=3)

    def test_commit_leaves_the_new_object_on_the_document(self):
        self._run("add cylinder", _add_cylinder)
        self.assertIn("Cyl", [obj.Name for obj in self.document.Objects])

    def test_commit_deletes_the_snapshot_and_leaves_no_open_transaction(self):
        self._run("add cylinder", _add_cylinder)
        self.assertEqual(_snapshot_leftovers(), [])
        self.assertFalse(self.document.HasPendingTransaction)


class RollbackProofTest(_MutationFixture):
    def test_raising_op_rolls_back_and_proves_it_by_rehash(self):
        before = fingerprint(self.document)
        document, envelope = self._run("raising op", _raise_after_add)

        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertIsNotNone(envelope["detail"])
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertTrue(fingerprints_equal(fingerprint(document), before))
        self.assertNotIn("Sph", [obj.Name for obj in document.Objects])

    def test_the_exception_message_becomes_the_human_readable_explanation(self):
        _, envelope = self._run("raising op", _raise_after_add)
        explanation = envelope["structured_content"]["mutation"]["post_verify"]["explanation"]
        self.assertIn("planted op failure", explanation)
        self.assertIn("RuntimeError", explanation)

    def test_hash_mismatch_escalates_to_the_snapshot_restore_and_reports_the_path(self):
        before = fingerprint(self.document)
        with abort_proof_mismatch():
            document, envelope = self._run("6031 pattern", _add_then_fail)

        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertIsNotNone(block["snapshot_path"])
        self.assertIsNot(document, self.document, "no snapshot restore ran")
        self.assertTrue(fingerprints_equal(fingerprint(document), before))
        self.assertNotIn("Sph6031", [obj.Name for obj in document.Objects])

    def test_should_prove_the_abort_without_a_restore_when_only_the_bytes_differ(self):
        # Arrange
        # The recompute after an abort writes new B-rep bytes for every shape it rebuilds; on the
        # drawer copy 33 objects did. Their geometry is unchanged, so the abort alone is proven.
        self._add_padded_body()
        original = self.document
        real_equal = transaction.fingerprints_equal
        real_restore = transaction._restore_from_snapshot
        restores = []

        def recording_restore(document, snapshot_path):
            restores.append(snapshot_path)
            return real_restore(document, snapshot_path)

        transaction.fingerprints_equal = lambda left, right: False
        transaction._restore_from_snapshot = recording_restore

        # Act
        try:
            document, envelope = self._run("rebuilt bytes", _raise_after_add)
        finally:
            transaction.fingerprints_equal = real_equal
            transaction._restore_from_snapshot = real_restore

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"], block["post_verify"]["explanation"])
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertEqual(restores, [])
        self.assertIs(document, original)
        self.assertNotIn("Sph", [obj.Name for obj in document.Objects])
        self.assertEqual(_snapshot_leftovers(), [])

    def test_should_restore_the_snapshot_when_the_bytes_differ_and_undo_was_unavailable(self):
        # Arrange
        # With undo off the abort restored nothing, so equal mass properties prove nothing: a
        # 180 degree turn about a principal axis keeps them. Undo is really on here, so the abort
        # does restore and the mass properties match: only the reported undo state decides.
        self.document.UndoMode = 1
        real_enable_undo = shim.enable_undo
        real_equal = transaction.fingerprints_equal
        shim.enable_undo = lambda document: False
        transaction.fingerprints_equal = lambda left, right: False

        # Act
        try:
            document, envelope = self._run("undo unavailable", _raise_after_add)
        finally:
            shim.enable_undo = real_enable_undo
            transaction.fingerprints_equal = real_equal

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"], block["post_verify"]["explanation"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertNotIn("Sph", [obj.Name for obj in document.Objects])

    def test_should_hash_once_after_the_abort_and_report_that_record_when_a_gated_op_fails(self):
        # Arrange
        fp_before = fingerprint(self.document)
        real = transaction.fingerprint
        records = []

        def recording(document, fresh=False, **options):
            record = real(document, fresh, **options)
            records.append((fresh, record))
            return record

        transaction.fingerprint = recording

        # Act
        try:
            _, envelope = transaction.run_mutation(
                self.document, self.handle, "raising op", _raise_after_add, fp_before=fp_before
            )
        finally:
            transaction.fingerprint = real

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertEqual([fresh for fresh, _ in records], [True])
        self.assertEqual(block["fingerprint_before"]["digest"], fp_before["digest"])
        self.assertEqual(block["fingerprint_after"]["digest"], records[0][1]["digest"])

    def test_a_snapshot_restore_of_a_body_document_is_proven_on_mass_properties(self):
        # Reopening the snapshot re-serializes every shape, so a PartDesign document never gets
        # its B-rep digest back; the restore must still be provable.
        self._add_padded_body()
        before = fingerprint(self.document)
        with abort_proof_mismatch():
            document, envelope = self._run("forced restore", _raise_after_add)

        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"], block["post_verify"]["explanation"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertNotEqual(fingerprint(document)["digest"], before["digest"])
        self.assertNotIn("Sph", [obj.Name for obj in document.Objects])
        self.assertEqual(
            [entry["name"] for entry in fingerprint(document)["objects"]],
            [entry["name"] for entry in before["objects"]],
        )

    def test_a_raising_op_reports_the_audit_it_never_ran_as_unsupported(self):
        _, envelope = self._run("raising op", _raise_after_add)

        audit = envelope["structured_content"]["mutation"]["post_verify"]["tnp_audit"]
        self.assertEqual(audit["status"], "UNSUPPORTED")
        self.assertEqual(audit["findings"], [])

    def test_snapshot_restore_preserves_the_document_label(self):
        label = self.document.Label
        with abort_proof_mismatch():
            document, _ = self._run("6031 pattern", _add_then_fail)
        self.assertIsNot(document, self.document, "no snapshot restore ran")
        self.assertEqual(document.Label, label)

    def test_rollback_deletes_the_snapshot_on_both_proof_paths(self):
        document, _ = self._run("raising op", _raise_after_add)
        self.assertEqual(_snapshot_leftovers(), [])
        with abort_proof_mismatch():
            restored, _ = self._run("6031 pattern", _add_then_fail, document=document)
        self.assertIsNot(restored, document, "no snapshot restore ran")
        self.assertEqual(_snapshot_leftovers(), [])

    def test_rollback_leaves_no_open_transaction(self):
        document, _ = self._run("raising op", _raise_after_add)
        self.assertFalse(document.HasPendingTransaction)

    def test_an_unprovable_rollback_never_claims_restoration_and_keeps_the_snapshot(self):
        """A snapshot that cannot reproduce the pre-state must report, not assert, restoration."""
        restore = transaction._restore_from_snapshot

        def _restore_to_a_divergent_state(document, snapshot_path):
            # Restore, then plant an extra object so the re-asserted hash cannot match.
            restored = restore(document, snapshot_path)
            restored.addObject("Part::Sphere", "Unrestorable")
            restored.recompute()
            return restored

        transaction._restore_from_snapshot = _restore_to_a_divergent_state
        try:
            with abort_proof_mismatch():
                document, envelope = self._run("6031 pattern", _add_then_fail)
        finally:
            transaction._restore_from_snapshot = restore

        block = envelope["structured_content"]["mutation"]
        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertFalse(block["rolled_back"])
        self.assertIsNone(block["rollback_proven"])
        self.assertIn("could not be proven", block["post_verify"]["explanation"])
        self.assertTrue(os.path.isfile(block["snapshot_path"]))
        unrestored = [e for e in block["changed"] if e["name"] == "Unrestorable"]
        self.assertEqual(len(unrestored), 1, block["changed"])
        self.assertIsNone(unrestored[0]["before"])
        self.assertGreater(unrestored[0]["after"]["volume"], 0.0)
        del document


class EarlyStopProofTest(_MutationFixture):
    """The in-place proof pass stops at the first object whose mass properties differ."""

    def _add_named_box(self, name, size):
        box = self.document.addObject("Part::Box", name)
        box.Length = box.Width = box.Height = size
        self.document.recompute()
        return box

    def _add_link(self):
        link = self.document.addObject("App::Link", "Link")
        link.LinkedObject = self.document.getObject("Box")
        link.Placement = App.Placement(App.Vector(50, 0, 0), App.Rotation())
        self.document.recompute()
        return link

    def test_Should_stop_the_proof_pass_at_the_first_changed_object_When_the_abort_keeps_a_change(
        self,
    ):
        # Arrange
        self._add_named_box("Above", 1.0)
        self._add_named_box("Zenith", 2.0)
        fp_before = fingerprint(self.document)
        real_fingerprint = transaction.fingerprint
        real_massprops = fingerprint_module._massprops
        proof_records, proof_volumes, cache_kept = [], [], []

        def measuring(shape):
            proof_volumes.append(round(float(shape.Volume), 3))
            return real_massprops(shape)

        def proof_pass(document, fresh=False, **options):
            if options.get("expected") is None:
                return real_fingerprint(document, fresh, **options)
            cache_before = fingerprint_module._ENTRY_CACHE.get(document.Name)
            fingerprint_module._massprops = measuring
            try:
                record = real_fingerprint(document, fresh, **options)
            finally:
                fingerprint_module._massprops = real_massprops
            cache_kept.append(fingerprint_module._ENTRY_CACHE.get(document.Name) is cache_before)
            proof_records.append(record)
            return record

        def lengthen_then_fail(document):
            document.getObject("Box").Length = 99.0
            raise RuntimeError("planted failure after a geometry change")

        transaction.fingerprint = proof_pass

        # Act
        try:
            with abort_restores_nothing(self.registry, self.handle):
                wrapped = self.registry.with_document(self.handle, lambda _h, d: d)
                document, envelope = self._run("lengthen", lengthen_then_fail, document=wrapped)
        finally:
            transaction.fingerprint = real_fingerprint

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(proof_records, [None])
        self.assertEqual(proof_volumes, [1.0, 99.0 * BOX_W * BOX_H])
        self.assertEqual(cache_kept, [True])
        self.assertTrue(block["rolled_back"], block["post_verify"]["explanation"])
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        restored = fingerprint(document, fresh=True)
        self.assertEqual(block["fingerprint_after"]["digest"], restored["digest"])
        self.assertTrue(massprops_equal(restored, fp_before))
        self.assertEqual(document.getObject("Box").Length.Value, BOX_L)

    def test_Should_return_the_plain_fresh_record_When_no_entry_differs(self):
        # Arrange
        self._add_link()
        expected = fingerprint(self.document, fresh=True)

        # Act
        record = fingerprint(self.document, fresh=True, expected=expected)

        # Assert
        self.assertEqual(record, fingerprint(self.document, fresh=True))

    def test_Should_return_the_full_record_When_only_the_bytes_differ(self):
        # Arrange
        self._add_link()
        plain = fingerprint(self.document, fresh=True)
        expected = copy.deepcopy(plain)
        for entry in expected["objects"]:
            entry["brep_sha256"] = "0" * 64

        # Act
        record = fingerprint(self.document, fresh=True, expected=expected)

        # Assert
        self.assertEqual(record, plain)

    def test_Should_stop_without_a_cache_write_When_a_link_entry_differs(self):
        # Arrange
        self._add_link()
        expected = copy.deepcopy(fingerprint(self.document))
        next(e for e in expected["objects"] if e["name"] == "Link")["massprops"]["volume"] += 1.0
        cache_before = fingerprint_module._ENTRY_CACHE.get(self.document.Name)

        # Act
        record = fingerprint(self.document, fresh=True, expected=expected)

        # Assert
        self.assertIsNone(record)
        self.assertIs(fingerprint_module._ENTRY_CACHE.get(self.document.Name), cache_before)

    def test_Should_stop_When_expected_lacks_an_object(self):
        # Arrange
        self._add_named_box("Zenith", 2.0)
        expected = copy.deepcopy(fingerprint(self.document, fresh=True))
        expected["objects"] = [e for e in expected["objects"] if e["name"] != "Zenith"]

        # Act
        record = fingerprint(self.document, fresh=True, expected=expected)

        # Assert
        self.assertIsNone(record)


class _FailingDocument:
    """Delegates to a real document, raising ``_PlantedFailure`` from one named method.

    Injects an I/O or kernel failure at a single bracket step without touching the module under
    test, so the wrapper sees a document whose ``saveCopy``/``commitTransaction`` behaves like a
    full disk or a kernel refusal.
    """

    def __init__(self, inner, method):
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_method", method)

    def __getattr__(self, item):
        if item == object.__getattribute__(self, "_method"):
            raise _PlantedFailure(f"planted {item} failure")
        return getattr(object.__getattribute__(self, "_inner"), item)

    def __setattr__(self, item, value):
        setattr(object.__getattribute__(self, "_inner"), item, value)


class _PlantedFailure(RuntimeError):
    """The failure the bracket-guard tests inject."""


class BracketGuardTest(_MutationFixture):
    """Every step of the bracket that can raise must still return a terminal envelope.

    Covers the calls outside the op/recompute/post_verify try: the ``saveCopy`` snapshot write,
    the fingerprints on both sides of the bracket, and the commit. Each must close the
    transaction (R5), release or report the snapshot (R6) and hand the caller an envelope.
    """

    def _assert_the_audit_that_ran_is_reported(self, block):
        """A commit failure comes after a passing post-verify, so its audit did run."""
        if not shim.element_map_available():
            self.skipTest("element map unavailable; the audit reports UNSUPPORTED by design")
        self.assertEqual(block["post_verify"]["tnp_audit"]["status"], "CLEAN")

    def _assert_closed_failure(self, envelope, document):
        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertIsNotNone(envelope["detail"])
        self.assertFalse(document.HasPendingTransaction)
        block = envelope["structured_content"]["mutation"]
        self.assertFalse(block["post_verify"]["passed"])
        self.assertIn("planted", block["post_verify"]["explanation"])
        return block

    def test_a_failing_savecopy_returns_an_envelope_and_leaks_no_snapshot(self):
        before = fingerprint(self.document)
        document, envelope = self._run(
            "unwritable snapshot",
            _add_cylinder,
            document=_FailingDocument(self.document, "saveCopy"),
        )

        block = self._assert_closed_failure(envelope, self.document)
        # The fingerprint was taken before saveCopy failed, so the block reports it.
        self.assertEqual(block["fingerprint_before"]["digest"], before["digest"])
        self.assertEqual(_snapshot_leftovers(), [])
        self.assertNotIn("Cyl", [obj.Name for obj in self.document.Objects])
        del document

    def test_a_failing_post_commit_fingerprint_is_reported_rather_than_raised(self):
        """The commit already happened, so the envelope must report it, not claim a rollback."""
        before = fingerprint(self.document)
        real = transaction.fingerprint
        calls = {"n": 0}

        def _fail_after_the_first(document, fresh=False):
            calls["n"] += 1
            if calls["n"] >= 2:
                raise _PlantedFailure("planted post-commit fingerprint failure")
            return real(document, fresh)

        transaction.fingerprint = _fail_after_the_first
        try:
            document, envelope = self._run("post-commit hash", _add_cylinder)
        finally:
            transaction.fingerprint = real

        block = self._assert_closed_failure(envelope, document)
        self._assert_the_audit_that_ran_is_reported(block)
        # The mutation is committed and cannot be undone from here, so it must not be reported
        # as rolled back, and the after-fingerprint it could not take stays absent.
        self.assertFalse(block["rolled_back"])
        self.assertIsNone(block["rollback_proven"])
        self.assertIsNone(block["fingerprint_after"])
        self.assertEqual(block["fingerprint_before"]["digest"], before["digest"])
        self.assertIn("Cyl", [obj.Name for obj in document.Objects])
        # R6: the document diverged from the snapshot's state, so the snapshot is kept and named.
        self.assertIsNotNone(block["snapshot_path"])
        self.assertTrue(os.path.isfile(block["snapshot_path"]))

    def test_a_failing_pre_bracket_fingerprint_returns_an_envelope_and_opens_no_transaction(self):
        real = transaction.fingerprint

        def _always_fails(document, fresh=False):
            raise _PlantedFailure("planted pre-bracket fingerprint failure")

        transaction.fingerprint = _always_fails
        try:
            document, envelope = self._run("pre-bracket hash", _add_cylinder)
        finally:
            transaction.fingerprint = real

        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertFalse(document.HasPendingTransaction)
        self.assertEqual(_snapshot_leftovers(), [])
        self.assertNotIn("Cyl", [obj.Name for obj in document.Objects])

    def test_a_failing_commit_closes_the_transaction_and_rolls_back(self):
        """R5: a commit that raises must not leave the transaction open for the next one to eat."""
        before = fingerprint(self.document)
        document, envelope = self._run(
            "failing commit",
            _add_cylinder,
            document=_FailingDocument(self.document, "commitTransaction"),
        )

        block = self._assert_closed_failure(envelope, self.document)
        self._assert_the_audit_that_ran_is_reported(block)
        self.assertTrue(fingerprints_equal(fingerprint(self.document), before))
        self.assertNotIn("Cyl", [obj.Name for obj in self.document.Objects])
        self.assertEqual(_snapshot_leftovers(), [])
        del document


class PostVerifyFailureTest(_MutationFixture):
    def test_an_object_failing_isvalid_fails_post_verify_and_rolls_back(self):
        before = fingerprint(self.document)

        def op(document):
            # A pad with no profile cannot execute, so it stays invalid after the recompute.
            document.addObject("PartDesign::Pad", "BadPad")
            return ["BadPad"]

        document, envelope = self._run("invalid pad", op)

        self.assertNotEqual(envelope["status"], "OK")
        block = envelope["structured_content"]["mutation"]
        self.assertFalse(block["post_verify"]["passed"])
        self.assertTrue(block["rolled_back"])
        self.assertIsNotNone(block["post_verify"]["explanation"])
        self.assertTrue(fingerprints_equal(fingerprint(document), before))

    def test_an_unconstrained_sketch_hard_fails_post_verify_and_names_the_sketch(self):
        before = fingerprint(self.document)

        def op(document):
            sketch = document.addObject("Sketcher::SketchObject", "LooseSketch")
            sketch.addGeometry(Part.LineSegment(App.Vector(0, 0, 0), App.Vector(10, 0, 0)), False)
            return ["LooseSketch"]

        document, envelope = self._run("loose sketch", op)

        block = envelope["structured_content"]["mutation"]
        self.assertFalse(block["post_verify"]["passed"])
        self.assertFalse(block["post_verify"]["fully_constrained"])
        self.assertIn("LooseSketch", block["post_verify"]["explanation"])
        self.assertTrue(block["rolled_back"])
        self.assertTrue(fingerprints_equal(fingerprint(document), before))

    def test_recompute_failure_classes_as_recompute_error(self):
        def op(document):
            document.addObject("PartDesign::Pad", "BadPad")
            return ["BadPad"]

        _, envelope = self._run("invalid pad", op)
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        self.assertFalse(
            envelope["structured_content"]["mutation"]["post_verify"]["recompute_clean"]
        )


class NotMeasuredTest(_MutationFixture):
    def _block_from_failed_shape_with_a_touched_sketch(self):
        """Drive the ``verify_shape`` raise path with a sketch also in ``touched``.

        The op touches both a shape-bearing object and a sketch. ``verify_shape`` is made to
        raise, so the block returns before the sketch loop runs.
        """

        def op(document):
            cylinder = document.addObject("Part::Cylinder", "Cyl")
            cylinder.Radius = CYL_R
            cylinder.Height = CYL_H
            document.addObject("Sketcher::SketchObject", "Untouched")
            return ["Cyl", "Untouched"]

        real = verify.verify_shape

        def _always_fails(*args, **kwargs):
            raise ValidationError("planted verify_shape failure")

        verify.verify_shape = _always_fails
        try:
            _, envelope = self._run("shape raises", op)
        finally:
            verify.verify_shape = real

        return envelope["structured_content"]["mutation"]

    def _block_from_raised_verify_sketch(self):
        """Drive the ``verify_sketch`` raise path so no shape is graded on that step."""

        def op(document):
            document.addObject("Sketcher::SketchObject", "Ungraded")
            return ["Ungraded"]

        real = verify.verify_sketch

        def _always_fails(*args, **kwargs):
            raise ValidationError("planted verify_sketch failure")

        verify.verify_sketch = _always_fails
        try:
            _, envelope = self._run("sketch raises", op)
        finally:
            verify.verify_sketch = real

        return envelope["structured_content"]["mutation"]

    def _block_from_successful_mutation(self):
        _, envelope = self._run("add cylinder", _add_cylinder)
        return envelope["structured_content"]["mutation"]

    def test_a_shape_failure_reports_the_sketch_grade_as_not_measured(self):
        """The sketch loop never ran, so its verdict is unmeasured rather than inapplicable.

        ``None`` means no sketch was involved. Reporting it here would claim a measurement of a
        sketch the op touched but never graded.
        """
        block = self._block_from_failed_shape_with_a_touched_sketch()

        self.assertEqual(block["post_verify"]["fully_constrained"], "not_measured")

    def test_a_sketch_grading_failure_reports_validity_as_not_measured(self):
        block = self._block_from_raised_verify_sketch()

        self.assertEqual(block["post_verify"]["is_valid"], "not_measured")

    def test_a_successful_mutation_reports_real_booleans(self):
        # Pins the boundary: the sentinel must not leak onto a path that did measure.
        block = self._block_from_successful_mutation()

        self.assertIsInstance(block["post_verify"]["is_valid"], bool)
        self.assertIsInstance(block["post_verify"]["fully_constrained"], (bool, type(None)))


class NullShapeFingerprintTest(_MutationFixture):
    def test_an_object_with_a_null_shape_enters_the_digest(self):
        # A feature whose shape went null (a broken Tip) must not vanish from the fingerprint,
        # or a rollback that left it broken would hash equal to the pre-mutation state.
        before = fingerprint(self.document)
        self.document.addObject("Sketcher::SketchObject", "Empty")
        self.document.recompute()

        after = fingerprint(self.document)

        self.assertNotEqual(after["digest"], before["digest"])
        entry = next(e for e in after["objects"] if e["name"] == "Empty")
        self.assertEqual(entry["brep_sha256"], hashlib.sha256(b"").hexdigest())
        self.assertEqual(entry["massprops"]["volume"], 0.0)


class DisplayMeshFingerprintTest(_MutationFixture):
    def test_should_keep_the_centre_of_a_sketch_compound_when_a_display_mesh_is_attached(self):
        # Arrange
        # The GUI view providers clear and rebuild the display mesh on recompute, also on sketch
        # edges shared with a downstream solid. A centre read from a mesh-aware box then moves
        # on an unchanged sketch and the abort's mass-property proof fails.
        sketch = self.document.addObject("Sketcher::SketchObject", "Arcs")
        normal = App.Vector(0, 0, 1)
        sketch.addGeometry(
            Part.ArcOfCircle(Part.Circle(App.Vector(0, 0, 0), normal, 10.0), 0.3, 2.0)
        )
        sketch.addGeometry(
            Part.ArcOfCircle(Part.Circle(App.Vector(40, 0, 0), normal, 5.0), 0.2, 1.3)
        )
        self.document.recompute()
        self.assertFalse(hasattr(sketch.Shape, "CenterOfMass"), sketch.Shape.ShapeType)
        before = fingerprint(self.document, fresh=True)

        # Act
        sketch.Shape.tessellate(1.0)
        after = fingerprint(self.document, fresh=True)

        # Assert
        def centre(record):
            return next(e for e in record["objects"] if e["name"] == "Arcs")["massprops"]["com"]

        self.assertEqual(centre(after), centre(before))


class SerializerTagTest(_MutationFixture):
    def test_cross_tag_comparison_propagates_the_contract_value_error(self):
        record = fingerprint(self.document)
        other_tag = "exportBrep" if record["serializer"] == "exportBinary" else "exportBinary"
        mismatched = dict(record, serializer=other_tag)
        with self.assertRaises(ValueError):
            fingerprints_equal(record, mismatched)


class TnpGuardTest(_MutationFixture):
    def test_snapshot_records_a_sketch_external_geometry_reference(self):
        sketch = self.document.addObject("Sketcher::SketchObject", "Ext")
        sketch.AttachmentSupport = [(self.document.getObject("Box"), ["Face1"])]
        self.document.recompute()

        records = tnp_guard.snapshot_references(self.document)
        attachment = [r for r in records if r["prop"] == "AttachmentSupport"]
        self.assertEqual(len(attachment), 1)
        self.assertEqual(attachment[0]["owner"], "Ext")
        self.assertEqual(attachment[0]["target"], "Box")
        self.assertEqual(attachment[0]["entries"][0]["indexed"], "Face1")

    def test_clean_document_audits_clean(self):
        audit = tnp_guard.audit_references(
            self.document, tnp_guard.snapshot_references(self.document)
        )
        if shim.element_map_available():
            self.assertEqual(audit["status"], "CLEAN")
            self.assertEqual(audit["findings"], [])
        else:
            self.assertEqual(audit["status"], "UNSUPPORTED")

    def test_layer_zero_flags_an_invalid_object(self):
        if not shim.element_map_available():
            self.skipTest("element map unavailable; the guard reports UNSUPPORTED by design")
        snapshot = tnp_guard.snapshot_references(self.document)
        self.document.addObject("PartDesign::Pad", "BadPad")
        self.document.recompute()

        audit = tnp_guard.audit_references(self.document, snapshot)
        self.assertEqual(audit["status"], "FLAGGED")
        self.assertEqual([f["verdict"] for f in audit["findings"]], ["BROKEN"])
        self.assertEqual(audit["findings"][0]["owner"], "BadPad")
        self.assertEqual(audit["findings"][0]["layer"], 0)

    def test_unsupported_reports_no_pass_when_the_element_map_is_unavailable(self):
        sketch = self.document.addObject("Sketcher::SketchObject", "Ext")
        sketch.AttachmentSupport = [(self.document.getObject("Box"), ["Face1"])]
        self.document.recompute()
        snapshot = tnp_guard.snapshot_references(self.document)

        probe = shim.element_map_available
        shim.element_map_available = lambda: False
        try:
            audit = tnp_guard.audit_references(self.document, snapshot)
        finally:
            shim.element_map_available = probe

        self.assertEqual(audit["status"], "UNSUPPORTED")
        self.assertTrue(audit["findings"])
        self.assertEqual({f["verdict"] for f in audit["findings"]}, {"UNSUPPORTED"})

    def test_should_count_every_verdict_and_keep_only_non_pass_findings_when_flagged(self):
        # Arrange
        def _finding(owner, verdict):
            return {"owner": owner, "prop": "Base", "verdict": verdict, "layer": 1}

        planted = (
            [_finding(f"Feature{i:03d}", "PASS") for i in range(40)]
            + [_finding("Fillet", "REPOINTED"), _finding("Chamfer", "REPOINTED")]
            + [_finding("Sketch", "RE_BASELINED")]
        )
        real = tnp_guard.audit_references
        tnp_guard.audit_references = lambda *_args, **_kwargs: {
            "status": "FLAGGED",
            "element_map_version": "4",
            "findings": list(planted),
        }

        # Act
        try:
            _, envelope = self._run("add cylinder", _add_cylinder)
        finally:
            tnp_guard.audit_references = real

        # Assert
        block = envelope["structured_content"]["mutation"]
        audit = block["post_verify"]["tnp_audit"]
        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertIn("2 reference(s)", block["post_verify"]["explanation"])
        self.assertEqual(audit["counts"], {"PASS": 40, "REPOINTED": 2, "RE_BASELINED": 1})
        self.assertEqual(audit["findings"], planted[40:])
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["changed"], [])

    def test_mutation_reports_unsupported_in_its_tnp_block_without_failing_on_that_alone(self):
        probe = shim.element_map_available
        shim.element_map_available = lambda: False
        try:
            _, envelope = self._run("add cylinder", _add_cylinder)
        finally:
            shim.element_map_available = probe

        block = envelope["structured_content"]["mutation"]
        self.assertEqual(envelope["status"], "OK")
        self.assertTrue(block["post_verify"]["passed"])
        self.assertEqual(block["post_verify"]["tnp_audit"]["status"], "UNSUPPORTED")


class UndoProbeTest(_MutationFixture):
    def test_enable_undo_reports_the_state_the_document_actually_holds(self):
        self.document.UndoMode = 0
        self.assertTrue(shim.enable_undo(self.document))
        self.assertEqual(self.document.UndoMode, 1)


class AuditRecordTest(_MutationFixture):
    class _RecordingSink:
        def __init__(self):
            self.lines = []

        def before(self, event, tool, doc, params, fingerprint_before=None):
            self.lines.append(("before", event, tool, doc, fingerprint_before))

        def after(
            self,
            event,
            tool,
            doc,
            params,
            verdict,
            fingerprint_before=None,
            fingerprint_after=None,
            rollback=None,
        ):
            self.lines.append(
                (
                    "after",
                    event,
                    tool,
                    doc,
                    verdict,
                    fingerprint_before,
                    fingerprint_after,
                    rollback,
                )
            )

    def test_a_committed_mutation_writes_both_digests(self):
        sink = self._RecordingSink()
        before = fingerprint(self.document)
        transaction.run_mutation(
            self.document,
            self.handle,
            "add cylinder",
            _add_cylinder,
            audit_sink=sink,
            tool="feature_pad",
            params={"length": 5},
        )

        pre, post = sink.lines
        self.assertEqual(pre[:4], ("before", "mutation", "feature_pad", self.handle))
        self.assertEqual(pre[4], before["digest"])
        self.assertEqual(post[4], "OK")
        self.assertEqual(post[5], before["digest"])
        self.assertIsNotNone(post[6])
        self.assertNotEqual(post[6], before["digest"])
        self.assertFalse(post[7]["rolled_back"])

    def test_a_rolled_back_mutation_writes_the_rollback_block_and_both_digests(self):
        sink = self._RecordingSink()
        before = fingerprint(self.document)
        transaction.run_mutation(
            self.document,
            self.handle,
            "raising op",
            _raise_after_add,
            audit_sink=sink,
            tool="feature_pad",
            params={},
        )

        post = sink.lines[-1]
        self.assertEqual(post[5], before["digest"])
        self.assertEqual(post[6], before["digest"])
        self.assertTrue(post[7]["rolled_back"])
        self.assertEqual(post[7]["rollback_proven"], "rolled_back_verified")
        self.assertIn("planted op failure", post[7]["explanation"])

    def test_with_no_sink_passed_the_lines_go_to_the_host_sink(self):
        sink = self._RecordingSink()
        previous = confirm.set_approval_sink(sink)
        try:
            transaction.run_mutation(
                self.document, self.handle, "add cylinder", _add_cylinder, tool="feature_pad"
            )
        finally:
            confirm.set_approval_sink(previous)

        self.assertEqual([line[0] for line in sink.lines], ["before", "after"])

    def test_a_preview_copy_writes_no_mutation_lines_to_the_host_sink(self):
        sink = self._RecordingSink()
        previous = confirm.set_approval_sink(sink)
        try:
            with confirm.preview_exemption():
                transaction.run_mutation(
                    self.document, self.handle, "add cylinder", _add_cylinder, tool="feature_pad"
                )
        finally:
            confirm.set_approval_sink(previous)

        self.assertEqual(sink.lines, [])

    def test_a_setup_failure_still_writes_both_lines(self):
        # The adapters skip their own pair for an envelope carrying a mutation block, so every
        # path that returns one must write the pair itself.
        sink = self._RecordingSink()
        real = transaction.fingerprint

        def _always_fails(document, fresh=False):
            raise RuntimeError("planted pre-bracket fingerprint failure")

        transaction.fingerprint = _always_fails
        try:
            transaction.run_mutation(
                self.document,
                self.handle,
                "pre-bracket hash",
                _add_cylinder,
                audit_sink=sink,
                tool="feature_pad",
            )
        finally:
            transaction.fingerprint = real

        pre, post = sink.lines
        self.assertEqual(pre, ("before", "mutation", "feature_pad", self.handle, None))
        self.assertEqual(post[4], "SPEC_FAILED")
        self.assertIsNone(post[5])


class ApplicationTransactionTest(_MutationFixture):
    """No exit path of the bracket leaves the application's active transaction open."""

    def _assert_none_open(self):
        self.assertIsNone(App.getActiveTransaction())

    def test_Should_leave_no_transaction_open_When_the_op_writes_nothing_and_commits(self):
        # Arrange
        def write_nothing(document):
            return []

        # Act
        _, envelope = self._run("write nothing", write_nothing)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self._assert_none_open()

    def test_Should_leave_no_transaction_open_When_the_op_raises_before_its_first_write(self):
        # Arrange
        def refuse(document):
            raise RuntimeError("refused before the first write")

        # Act
        _, envelope = self._run("refuse", refuse)

        # Assert
        self.assertNotEqual(envelope["status"], "OK")
        self._assert_none_open()

    def test_Should_leave_no_transaction_open_When_the_op_writes_and_commits(self):
        # Act
        _, envelope = self._run("add a cylinder", _add_cylinder)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self._assert_none_open()

    def test_Should_leave_no_transaction_open_When_the_op_writes_and_fails(self):
        # Act
        _, envelope = self._run("add then fail", _raise_after_add)

        # Assert
        self.assertNotEqual(envelope["status"], "OK")
        self._assert_none_open()

    def test_Should_let_the_next_undo_revert_the_next_change_When_a_no_write_call_came_first(self):
        # Arrange
        self._run("write nothing", lambda document: [])
        self._run("add a cylinder", _add_cylinder)

        # Act
        undone = self.registry.document_undo(doc=self.handle)

        # Assert
        self.assertEqual(undone["status"], "OK", undone.get("detail"))
        self.assertIsNone(self.document.getObject("Cyl"))

    def test_Should_leave_a_transaction_of_another_name_open_When_closing_the_bracket_name(self):
        # Arrange
        App.setActiveTransaction("user command")

        # Act
        shim.close_pending_transaction("buddy: set expressions 1")

        # Assert
        active = App.getActiveTransaction()
        App.closeActiveTransaction(True)
        self.assertIsNotNone(active)
        self.assertEqual(active[0], "user command")

    def test_Should_close_the_transaction_of_the_bracket_name_When_it_is_left_open(self):
        # Arrange
        App.setActiveTransaction("buddy: set expressions 1")

        # Act
        shim.close_pending_transaction("buddy: set expressions 1")

        # Assert
        self.assertIsNone(App.getActiveTransaction())


_DOCUMENT_PARAMETERS = "User parameter:BaseApp/Preferences/Document"


class _SaveCopySpy:
    """Delegates to a real document and records what ``saveCopy`` ran under and wrote.

    ``seen`` holds the Document settings at the call; ``entries`` the zip entry names of the file
    it wrote. With ``fail`` the call raises after reading the settings, as a full disk would.
    """

    def __init__(self, inner, fail=False):
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_fail", fail)
        object.__setattr__(self, "seen", [])
        object.__setattr__(self, "entries", [])

    def __getattr__(self, item):
        return getattr(object.__getattribute__(self, "_inner"), item)

    def __setattr__(self, item, value):
        setattr(object.__getattribute__(self, "_inner"), item, value)

    def saveCopy(self, path):  # noqa: N802 - FreeCAD's name
        parameters = App.ParamGet(_DOCUMENT_PARAMETERS)
        self.seen.append(
            (
                parameters.GetBool("SaveBinaryBrep", False),
                parameters.GetInt("CompressionLevel", -1),
                parameters.GetBool("SaveThumbnail", True),
            )
        )
        if object.__getattribute__(self, "_fail"):
            raise _PlantedFailure("planted saveCopy failure")
        object.__getattribute__(self, "_inner").saveCopy(path)
        with zipfile.ZipFile(path) as archive:
            self.entries.extend(entry.filename for entry in archive.infolist())


def _shape_entry_names(archive):
    return [entry.filename for entry in archive.infolist() if not entry.filename.endswith(".xml")]


class SnapshotSaveSettingsTest(_MutationFixture):
    """The snapshot is written as binary BRep at a low zip level; the operator's values survive."""

    OPERATOR_LEVEL = 9

    def setUp(self):
        super().setUp()
        self.parameters = App.ParamGet(_DOCUMENT_PARAMETERS)
        profile_before = {
            "binary": self._stored(
                "SaveBinaryBrep", self.parameters.GetBools, self.parameters.GetBool
            ),
            "level": self._stored(
                "CompressionLevel", self.parameters.GetInts, self.parameters.GetInt
            ),
            "thumbnail": self._stored(
                "SaveThumbnail", self.parameters.GetBools, self.parameters.GetBool
            ),
        }
        self.addCleanup(self._put_back_profile, profile_before)
        self.parameters.SetBool("SaveBinaryBrep", False)
        self.parameters.SetInt("CompressionLevel", self.OPERATOR_LEVEL)

    @staticmethod
    def _stored(key, listing, read):
        return read(key) if key in listing() else None

    def _put_back_profile(self, profile_before):
        self._remove_settings()
        if profile_before["binary"] is not None:
            self.parameters.SetBool("SaveBinaryBrep", profile_before["binary"])
        if profile_before["level"] is not None:
            self.parameters.SetInt("CompressionLevel", profile_before["level"])
        if profile_before["thumbnail"] is not None:
            self.parameters.SetBool("SaveThumbnail", profile_before["thumbnail"])

    def _remove_settings(self):
        self.parameters.RemBool("SaveBinaryBrep")
        self.parameters.RemInt("CompressionLevel")
        self.parameters.RemBool("SaveThumbnail")

    def _operator_settings(self):
        return (
            self.parameters.GetBool("SaveBinaryBrep", True),
            self.parameters.GetInt("CompressionLevel", -1),
        )

    def test_should_write_the_snapshot_as_binary_brep_at_the_low_level_When_a_mutation_runs(self):
        # Arrange
        spy = _SaveCopySpy(self.document)

        # Act
        _, envelope = self._run("spied snapshot", _add_cylinder, document=spy)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(spy.seen, [(True, shim.SNAPSHOT_COMPRESSION_LEVEL, False)])
        self.assertTrue([name for name in spy.entries if name.endswith(".bin")], spy.entries)
        self.assertFalse([name for name in spy.entries if name.endswith(".brp")], spy.entries)

    def test_should_restore_the_operator_settings_When_a_mutation_commits(self):
        # Arrange
        expected = self._operator_settings()

        # Act
        self._run("commit", _add_cylinder)

        # Assert
        self.assertEqual(self._operator_settings(), expected)

    def test_should_remove_the_keys_When_the_operator_never_set_them(self):
        # Arrange
        self._remove_settings()

        # Act
        self._run("commit without keys", _add_cylinder)

        # Assert
        self.assertNotIn("SaveBinaryBrep", self.parameters.GetBools())
        self.assertNotIn("CompressionLevel", self.parameters.GetInts())

    def test_should_turn_the_thumbnail_off_inside_saveCopy_and_restore_it_When_the_operator_set_it(
        self,
    ):  # noqa: N802
        # Arrange
        self.parameters.SetBool("SaveThumbnail", True)
        spy = _SaveCopySpy(self.document)

        # Act
        self._run("thumbnail set", _add_cylinder, document=spy)

        # Assert
        self.assertEqual([thumbnail for _, _, thumbnail in spy.seen], [False])
        self.assertTrue(self.parameters.GetBool("SaveThumbnail", False))

    def test_should_remove_the_thumbnail_key_When_the_operator_never_set_it(self):
        # Arrange
        self.parameters.RemBool("SaveThumbnail")

        # Act
        self._run("thumbnail absent", _add_cylinder)

        # Assert
        self.assertNotIn("SaveThumbnail", self.parameters.GetBools())

    def test_should_restore_the_operator_settings_When_saveCopy_raises(self):  # noqa: N802
        # Arrange
        expected = self._operator_settings()
        spy = _SaveCopySpy(self.document, fail=True)

        # Act
        _, envelope = self._run("failing snapshot", _add_cylinder, document=spy)

        # Assert
        self.assertEqual(envelope["status"], "SPEC_FAILED")
        self.assertEqual(spy.seen, [(True, shim.SNAPSHOT_COMPRESSION_LEVEL, False)])
        self.assertEqual(self._operator_settings(), expected)

    def test_should_restore_the_pad_shapes_When_a_forced_rollback_reads_a_binary_snapshot(self):
        # Arrange
        self._add_padded_body()
        pad_volume = self.document.getObject("Pad").Shape.Volume
        before = fingerprint(self.document)

        # Act
        with abort_proof_mismatch():
            document, envelope = self._run("forced pad rollback", _raise_after_add)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertIsNot(document, self.document)
        restored = document.getObject("Pad").Shape
        self.assertFalse(restored.isNull())
        self.assertAlmostEqual(restored.Volume, pad_volume, places=6)
        self.assertEqual(
            [entry["name"] for entry in fingerprint(document)["objects"]],
            [entry["name"] for entry in before["objects"]],
        )

    def test_should_restore_and_prove_When_a_forced_rollback_reads_the_binary_snapshot(self):
        # Arrange
        before = fingerprint(self.document)
        expected = self._operator_settings()

        # Act
        with abort_proof_mismatch():
            document, envelope = self._run("forced snapshot rollback", _add_then_fail)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertIsNot(document, self.document)
        self.assertTrue(fingerprints_equal(fingerprint(document), before))
        self.assertEqual(self._operator_settings(), expected)

    def test_should_save_with_the_operator_settings_When_document_save_follows_a_mutation(self):
        # Arrange
        self._run("commit", _add_cylinder)
        expected = self._operator_settings()
        saved_path = os.path.join(temp_dir(), "operator_settings_save.FCStd")
        control_path = os.path.join(temp_dir(), "operator_settings_control.FCStd")
        self.document.saveCopy(control_path)

        # Act
        saved = self.registry.document_save(doc=self.handle, path=saved_path)

        # Assert
        self.assertEqual(saved["status"], "OK")
        self.assertEqual(self._operator_settings(), expected)
        with zipfile.ZipFile(saved_path) as archive, zipfile.ZipFile(control_path) as control:
            # Document.xml differs by the save-as label, so only the shape entries are compared.
            names = _shape_entry_names(archive)
            control_names = _shape_entry_names(control)
        self.assertFalse([name for name in names if name.endswith(".bin")], names)
        self.assertEqual(names, control_names)


if __name__ == "__main__":
    unittest.main()
