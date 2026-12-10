"""In-FreeCAD tests for ``recompute: false`` edits, the unverified set and its close (AD-5).

Run via ``FreeCADCmd tests/run_tests.py``. Covers the deferred ``post_verify`` block, CAP-5 (three
deferred edits then a recomputing edit run one passing ``close unverified`` transaction), the
``unverified.close_failed`` refusal at every close site, the digest-equal rollback of a failed
deferred edit (a dress-up that recomputes inside its op included), the seed on open, the re-seed
on undo, and a frozen ``Touched`` object that is not an error.
"""

import os
import shutil
import tempfile
import unittest
import zipfile
from unittest import mock

import FreeCAD as App

from freecad_buddy.usecases import (
    confirm,
    documents,
    features,
    fingerprint,
    preview,
    script_exec,
    shim,
    sketches,
    unverified,
    verify,
)
from freecad_buddy.usecases.documents import DocumentRegistry, ValidationError
from freecad_buddy.usecases import preview as preview_module
from freecad_buddy.usecases import screenshot, transaction
from infc.rollback_plant import abort_restores_nothing
from infc.test_feature_tools import _FeatureFixture, mm, sub

CLOSE_NAME = unverified.CLOSE_TRANSACTION_NAME


def _box(registry, handle, name, recompute):
    return features.feature_part_primitive(
        registry,
        doc=handle,
        kind="box",
        name=name,
        length=mm(10),
        width=mm(10),
        height=mm(10),
        recompute=recompute,
    )


class _Fixture(unittest.TestCase):
    def setUp(self):
        self._posture = confirm.set_auto_approve(True)
        self.registry = DocumentRegistry()
        created = self.registry.document_create("unverified_close")
        self.handle = created["structured_content"]["doc"]
        self._scratch = tempfile.mkdtemp(prefix="fcb-unverified-")

    def tearDown(self):
        confirm.set_auto_approve(self._posture)
        for name in list(App.listDocuments().keys()):
            App.closeDocument(name)
        shutil.rmtree(self._scratch, ignore_errors=True)

    def document(self):
        return self.registry.with_document(self.handle, lambda _h, d: d)

    def members(self):
        return self.registry.with_document(self.handle, lambda h, _d: self.registry.unverified(h))

    def close_entries(self):
        return [name for name in self.document().UndoNames if name == CLOSE_NAME]

    def break_box(self, name):
        """Leave ``name`` failing its next recompute: a box of length 0 raises in execute."""
        self.document().getObject(name).Length = 0


class DeferredEditTest(_Fixture):
    def test_should_commit_a_deferred_block_and_join_the_set_when_an_edit_skips_recompute(self):
        # Arrange
        name = "BoxA"

        # Act
        envelope = _box(self.registry, self.handle, name, recompute=False)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(envelope["status"], "OK")
        self.assertTrue(block["post_verify"]["deferred"])
        self.assertTrue(block["post_verify"]["passed"])
        self.assertEqual(block["post_verify"]["is_valid"], "not_measured")
        self.assertEqual(block["unverified"], ["BoxA"])
        self.assertEqual(block["frozen"], [])
        self.assertIn("Touched", self.document().getObject("BoxA").State)

    def test_should_report_an_empty_set_and_no_deferred_flag_when_an_edit_recomputes(self):
        # Arrange
        name = "BoxA"

        # Act
        envelope = _box(self.registry, self.handle, name, recompute=True)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertNotIn("deferred", block["post_verify"])
        self.assertEqual(block["unverified"], [])

    def test_should_run_one_passing_close_before_a_recomputing_edit_when_three_were_deferred(self):
        # Arrange
        for name in ("BoxA", "BoxB", "BoxC"):
            _box(self.registry, self.handle, name, recompute=False)
        self.assertEqual(self.members(), ["BoxA", "BoxB", "BoxC"])

        # Act
        envelope = _box(self.registry, self.handle, "BoxD", recompute=True)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(self.close_entries(), [CLOSE_NAME])
        self.assertEqual(self.members(), [])
        self.assertEqual(envelope["structured_content"]["mutation"]["unverified"], [])
        names = list(self.document().UndoNames)
        self.assertLess(
            next(i for i, name in enumerate(names) if name.endswith("BoxD")),
            names.index(CLOSE_NAME),
        )

    def test_should_refuse_and_keep_the_set_when_the_close_fails_before_a_recomputing_edit(self):
        # Arrange
        _box(self.registry, self.handle, "BoxA", recompute=False)
        self.break_box("BoxA")

        # Act
        envelope = _box(self.registry, self.handle, "BoxB", recompute=True)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        self.assertEqual(envelope["detail"]["code"], "unverified.close_failed")
        self.assertIs(envelope["detail"]["data"]["started"], False)
        self.assertEqual(envelope["detail"]["objects"], ["BoxA"])
        self.assertIsNone(self.document().getObject("BoxB"))
        self.assertEqual(self.members(), ["BoxA"])
        self.assertFalse(self.document().HasPendingTransaction)

    def test_should_roll_back_by_digest_equality_without_recompute_when_a_deferred_edit_fails(self):
        # Arrange
        _box(self.registry, self.handle, "BoxA", recompute=False)
        before = fingerprint.fingerprint(self.document(), fresh=True)
        calls = []
        real = features._part_primitive_values

        def fail_in_the_op(kind, given):
            calls.append(kind)
            if len(calls) > 1:
                raise RuntimeError("planted op failure")
            return real(kind, given)

        # Act
        with mock.patch.object(features, "_part_primitive_values", fail_in_the_op):
            envelope = _box(self.registry, self.handle, "BoxB", recompute=False)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertNotEqual(envelope["status"], "OK")
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertEqual(block["fingerprint_after"]["digest"], before["digest"])
        self.assertIsNone(self.document().getObject("BoxB"))
        self.assertIn("Touched", self.document().getObject("BoxA").State)
        self.assertEqual(self.members(), ["BoxA"])


class DeferredSketchTest(_Fixture):
    def test_should_leave_the_sketch_state_unread_and_join_the_set_when_a_sketch_edit_defers(self):
        # Arrange
        name = "Sk"

        # Act
        envelope = sketches.sketch_create(
            self.registry, doc=self.handle, name=name, plane="XY", recompute=False
        )

        # Assert
        content = envelope["structured_content"]
        self.assertEqual(envelope["status"], "OK")
        self.assertFalse(content["sketch_state"]["readable"])
        self.assertTrue(content["mutation"]["post_verify"]["deferred"])
        self.assertEqual(content["mutation"]["unverified"], ["Sk"])
        self.assertIn("recompute: false", envelope["text"])


class CloseSiteTest(_Fixture):
    def broken_set(self):
        _box(self.registry, self.handle, "BoxA", recompute=False)
        self.break_box("BoxA")

    def assert_refused(self, envelope):
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        self.assertEqual(envelope["detail"]["code"], "unverified.close_failed")
        self.assertIs(envelope["detail"]["data"]["started"], False)
        self.assertEqual(self.members(), ["BoxA"])

    def test_should_refuse_verify_recompute_when_the_close_fails(self):
        # Arrange
        self.broken_set()

        # Act
        envelope = verify.verify_recompute(self.registry, doc=self.handle)

        # Assert
        self.assert_refused(envelope)

    def test_should_refuse_verify_sketch_when_the_close_fails(self):
        # Arrange
        sketches.sketch_create(self.registry, doc=self.handle, name="Sk", plane="XY")
        self.broken_set()

        # Act
        envelope = verify.verify_sketch(self.registry, doc=self.handle, sketch="Sk")

        # Assert
        self.assert_refused(envelope)

    def test_should_not_run_the_script_when_a_recomputing_script_exec_meets_a_failing_close(self):
        # Arrange
        self.broken_set()

        # Act
        envelope = script_exec.script_exec(
            self.registry, self.handle, "doc.addObject('App::FeaturePython', 'Ran')", True
        )

        # Assert
        self.assert_refused(envelope)
        self.assertIsNone(self.document().getObject("Ran"))

    def test_should_run_the_script_without_a_close_when_script_exec_sets_recompute_false(self):
        # Arrange
        self.broken_set()

        # Act
        envelope = script_exec.script_exec(
            self.registry, self.handle, "doc.addObject('App::FeaturePython', 'Ran')", False
        )

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertIsNotNone(self.document().getObject("Ran"))
        self.assertIn("BoxA", envelope["structured_content"]["unverified"])

    def test_should_report_the_failing_member_when_document_recompute_closes_a_broken_set(self):
        # Arrange
        self.broken_set()

        # Act
        envelope = self.registry.document_recompute(self.handle)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        self.assertEqual(envelope["structured_content"]["unverified"], ["BoxA"])
        self.assertFalse(self.document().HasPendingTransaction)

    def test_should_empty_the_set_when_verify_recompute_closes_a_healthy_set(self):
        # Arrange
        _box(self.registry, self.handle, "BoxA", recompute=False)

        # Act
        envelope = verify.verify_recompute(self.registry, doc=self.handle)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(self.members(), [])
        self.assertNotIn("Touched", self.document().getObject("BoxA").State)

    def test_should_close_before_a_deferred_edit_that_reads_geometry_when_the_set_is_not_empty(
        self,
    ):
        # Arrange
        _box(self.registry, self.handle, "BoxB", recompute=True)
        self.broken_set()

        # Act
        envelope = features.feature_part_boolean(
            self.registry,
            doc=self.handle,
            operation="fuse",
            base="BoxB",
            tools=["BoxA"],
            name="Fused",
            recompute=False,
        )

        # Assert
        self.assert_refused(envelope)

    def test_should_not_close_before_a_deferred_edit_that_reads_no_geometry(self):
        # Arrange
        self.broken_set()

        # Act
        envelope = _box(self.registry, self.handle, "BoxB", recompute=False)

        # Assert
        self.assertEqual(envelope["status"], "OK")
        self.assertEqual(self.close_entries(), [])
        self.assertEqual(self.members(), ["BoxA", "BoxB"])


class PreviewTest(_FeatureFixture):
    """``preview_dry_run`` with a deferred set, under the confirm gate (auto-approve off)."""

    TABLE = {"feature_part_primitive": features.feature_part_primitive}

    def members(self):
        return self.registry.with_document(self.handle, lambda h, _d: self.registry.unverified(h))

    def operation(self):
        args = {"kind": "box", "name": "BoxP", "length": mm(10), "width": mm(10), "height": mm(10)}
        return {"tool": "feature_part_primitive", "args": args}

    def apply(self, token):
        return features.feature_part_primitive(
            self.registry,
            doc=self.handle,
            kind="box",
            name="BoxP",
            length=mm(10),
            width=mm(10),
            height=mm(10),
            confirm={"preview_id": token},
        )

    def defer_a_pad(self):
        """A deferred pad: its shape is null until a close rebuilds it, so the digest moves."""
        body = self.empty_body()
        self.rect_sketch(body, "Sk", 0, 0, 10, 10)
        features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Sk",
            name="PadA",
            length=mm(5),
            recompute=False,
        )
        confirm.set_auto_approve(False)
        self.assertIn("PadA", self.members())

    def preview_of(self, operation):
        return preview.preview_dry_run(
            self.registry, self.TABLE, None, doc=self.handle, operation=operation
        )

    def preview(self):
        return self.preview_of(self.operation())

    def test_should_apply_the_previewed_op_when_the_set_was_not_empty_at_preview(self):
        # Arrange
        self.defer_a_pad()
        envelope = self.preview()

        # Act
        applied = self.apply(envelope["structured_content"]["preview_id"])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(applied["status"], "OK", applied.get("detail"))
        self.assertEqual(self.members(), [])
        self.assertIsNotNone(self.document().getObject("BoxP"))

    def test_should_refuse_the_apply_when_the_document_changed_after_the_preview(self):
        # Arrange
        self.defer_a_pad()
        token = self.preview()["structured_content"]["preview_id"]
        self.document().getObject("PadA").Length = 8
        self.document().recompute()

        # Act
        act = lambda: self.apply(token)  # noqa: E731

        # Assert
        with self.assertRaises(ValidationError):
            act()
        self.assertIsNone(self.document().getObject("BoxP"))

    def test_should_leave_the_live_document_and_set_unchanged_when_a_preview_runs(self):
        # Arrange
        self.defer_a_pad()
        undo_before = list(self.document().UndoNames)
        members_before = self.members()

        # Act
        envelope = self.preview()

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(list(self.document().UndoNames), undo_before)
        self.assertEqual(self.members(), members_before)
        self.assertIn("Touched", self.document().getObject("PadA").State)

    def test_should_not_charge_the_unverified_rebuild_to_the_op_when_a_deferred_op_is_previewed(
        self,
    ):
        # Arrange
        self.defer_a_pad()
        operation = self.operation()
        operation["args"]["recompute"] = False

        # Act
        envelope = self.preview_of(operation)

        # Assert
        volume = envelope["structured_content"]["diff"]["deltas"]["volume"]
        self.assertAlmostEqual(volume["delta"], 1000.0, places=3)

    def test_should_refuse_the_preview_and_leave_the_op_unapplied_when_the_close_fails(self):
        # Arrange
        self.defer_a_pad()
        self.document().getObject("Sk").delGeometry(0)

        # Act
        envelope = self.preview()

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        self.assertEqual(envelope["detail"]["code"], "unverified.close_failed")
        self.assertIsNone(self.document().getObject("BoxP"))


class UndoAndOpenTest(_Fixture):
    def test_should_reseed_the_set_from_touched_objects_when_document_undo_runs(self):
        # Arrange
        _box(self.registry, self.handle, "BoxA", recompute=False)
        self.break_box("BoxA")
        _box(self.registry, self.handle, "BoxB", recompute=False)

        # Act
        envelope = self.registry.document_undo(self.handle)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        self.assertEqual(envelope["structured_content"]["unverified"], ["BoxA"])
        self.assertEqual(envelope["structured_content"]["frozen"], [])
        self.assertEqual(self.members(), ["BoxA"])

    def test_should_seed_the_set_from_saved_touched_objects_when_a_document_opens(self):
        # Arrange
        path = os.path.join(self._scratch, "touched.FCStd")
        _box(self.registry, self.handle, "BoxA", recompute=False)
        self.registry.document_save(self.handle, path)
        self.registry.document_close(self.handle)

        # Act
        opened = self.registry.document_open(path)

        # Assert
        self.handle = opened["structured_content"]["doc"]
        self.assertEqual(self.members(), ["BoxA"])


class AdoptTest(_Fixture):
    def test_should_seed_the_set_when_document_list_adopts_a_document_opened_elsewhere(self):
        # Arrange
        outside = App.newDocument("adopted_outside")
        outside.addObject("Part::Box", "Loose")

        # Act
        self.registry.document_list()

        # Assert
        handle = self.registry._handle_for(outside)
        self.assertIsNotNone(handle)
        self.assertEqual(self.registry._unverified[handle], {"Loose"})


class FrozenTouchedTest(_Fixture):
    def frozen_fixture(self, clean_box=None):
        """Reopen a saved document whose ``BoxA`` carries ``Freeze="1"`` and is ``Touched``.

        ``clean_box`` names a recomputed box saved beside it.
        """
        path = os.path.join(self._scratch, "frozen.FCStd")
        if clean_box is not None:
            _box(self.registry, self.handle, clean_box, recompute=True)
        _box(self.registry, self.handle, "BoxA", recompute=False)
        self.registry.document_save(self.handle, path)
        self.registry.document_close(self.handle)
        patched = os.path.join(self._scratch, "frozen-patched.FCStd")
        with zipfile.ZipFile(path) as source, zipfile.ZipFile(patched, "w") as target:
            for item in source.infolist():
                data = source.read(item.filename)
                if item.filename == "Document.xml":
                    text = data.decode("utf-8")
                    marker = '<Object type="Part::Box" name="BoxA"'
                    self.assertIn(marker, text)
                    data = text.replace(marker, marker + ' Freeze="1"', 1).encode("utf-8")
                target.writestr(item, data)
        opened = self.registry.document_open(patched)
        self.handle = opened["structured_content"]["doc"]

    def test_should_read_the_object_as_frozen_and_not_unverified_when_the_file_freezes_it(self):
        # Arrange
        self.frozen_fixture()

        # Act
        obj = self.document().getObject("BoxA")

        # Assert
        self.assertTrue(shim.is_frozen(obj))
        self.assertIn("Touched", obj.State)
        self.assertEqual(self.members(), [])

    def test_should_not_count_a_frozen_touched_object_as_an_error_when_the_state_is_swept(self):
        # Arrange
        self.frozen_fixture()
        frozen = self.document().getObject("BoxA")
        unfrozen = self.document().addObject("Part::Box", "BoxB")

        # Act
        frozen_is_error = documents.recompute_error_state(frozen)
        unfrozen_is_error = documents.recompute_error_state(unfrozen)

        # Assert
        self.assertIn("Touched", frozen.State)
        self.assertIn("Touched", unfrozen.State)
        self.assertFalse(frozen_is_error)
        self.assertTrue(unfrozen_is_error)

    def test_should_report_the_frozen_object_and_no_error_when_the_document_recomputes(self):
        # Arrange
        self.frozen_fixture()

        # Act
        recomputed = self.registry.document_recompute(self.handle)
        verified = verify.verify_recompute(self.registry, doc=self.handle)

        # Assert
        self.assertEqual(recomputed["status"], "OK")
        self.assertEqual(recomputed["structured_content"]["frozen"], ["BoxA"])
        self.assertEqual(verified["status"], "OK")

    def test_should_not_list_a_frozen_touched_object_when_the_preview_or_render_sweeps(self):
        # Arrange
        self.frozen_fixture()
        document = self.document()

        # Act
        swept = preview_module._error_sweep(document)
        dirty = screenshot._document_is_dirty(document)

        # Assert
        self.assertEqual(swept, [])
        self.assertFalse(dirty)

    def test_should_accept_a_frozen_touched_input_when_a_boolean_checks_its_inputs(self):
        # Arrange
        self.frozen_fixture(clean_box="BoxB")
        confirm.set_auto_approve(True)

        # Act
        envelope = features.feature_part_boolean(
            self.registry,
            doc=self.handle,
            operation="fuse",
            base="BoxB",
            tools=["BoxA"],
            name="Fused",
        )

        # Assert
        code = (envelope.get("detail") or {}).get("code")
        self.assertNotEqual(code, "part_boolean.untrusted_shape")

    def test_should_skip_a_frozen_member_when_the_close_runs(self):
        # Arrange
        self.frozen_fixture()
        self.registry.with_document(
            self.handle, lambda h, _d: self.registry._unverified.setdefault(h, set()).add("BoxA")
        )

        # Act
        refusal = self.registry.with_document(
            self.handle, lambda h, d: unverified.close_unverified(self.registry, h, d)
        )

        # Assert
        self.assertIsNone(refusal)
        self.assertEqual(self.members(), ["BoxA"])
        self.assertEqual(self.close_entries(), [])


class PreviewDeferredPadTest(_FeatureFixture):
    def setUp(self):
        super().setUp()
        confirm.set_auto_approve(False)

    def test_should_show_the_real_result_and_accept_the_deferred_apply_when_the_op_defers(self):
        # Arrange
        body = self.empty_body()
        self.rect_sketch(body, "Sk", 0, 0, 10, 10)
        args = {"body": "Body", "profile": "Sk", "name": "PadP", "length": mm(5)}
        operation = {"tool": "feature_pad", "args": {**args, "recompute": False}}
        table = {"feature_pad": features.feature_pad}

        # Act
        envelope = preview.preview_dry_run(
            self.registry, table, None, doc=self.handle, operation=operation
        )
        applied = features.feature_pad(
            self.registry,
            doc=self.handle,
            confirm={"preview_id": envelope["structured_content"]["preview_id"]},
            recompute=False,
            **args,
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        volume = envelope["structured_content"]["diff"]["deltas"]["volume"]
        self.assertAlmostEqual(volume["after"], 500.0, places=3)
        self.assertEqual(applied["status"], "OK", applied.get("detail"))
        self.assertTrue(applied["structured_content"]["mutation"]["post_verify"]["deferred"])


class DeferredDressUpTest(_FeatureFixture):
    def test_should_roll_back_digest_equal_when_a_deferred_dress_up_that_recomputes_in_its_op_fails(
        self,
    ):
        # Arrange
        body, base = self.block()
        shape = self.document().getObject(base).Shape
        before = fingerprint.fingerprint(self.document(), fresh=True)
        edges = [sub(base, f"Edge{i}") for i in range(1, len(shape.Edges) + 1)]

        # Act
        with mock.patch.object(
            features, "_check_dressed_every_edge", side_effect=RuntimeError("planted")
        ):
            envelope = features.feature_fillet(
                self.registry,
                doc=self.handle,
                body="Body",
                base=base,
                name="TooBig",
                edges=edges,
                radius=mm(1),
                recompute=False,
            )

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertNotEqual(envelope["status"], "OK")
        self.assertTrue(block["rolled_back"])
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertEqual(block["fingerprint_after"]["digest"], before["digest"])
        self.assertIsNone(self.document().getObject("TooBig"))


class StillTouchedTest(_Fixture):
    def test_should_refuse_and_keep_the_member_when_the_close_recompute_rebuilds_nothing(self):
        # Arrange
        _box(self.registry, self.handle, "BoxA", recompute=False)
        document = self.document()
        document.RecomputesFrozen = True

        # Act
        envelope = _box(self.registry, self.handle, "BoxB", recompute=True)

        # Assert
        self.assertEqual(envelope["status"], "RECOMPUTE_ERROR")
        self.assertEqual(envelope["detail"]["code"], "unverified.close_failed")
        self.assertIs(envelope["detail"]["data"]["started"], False)
        self.assertEqual(self.members(), ["BoxA"])
        self.assertIsNone(self.document().getObject("BoxB"))


class DeferredFilletReopenTest(_FeatureFixture):
    def test_should_keep_a_deferred_fillet_unverified_when_the_document_is_reopened(self):
        # Arrange
        _, base = self.block()
        shape = self.document().getObject(base).Shape
        vertical = [
            f"Edge{i}"
            for i, edge in enumerate(shape.Edges, 1)
            if abs(edge.Vertexes[0].Point.z - edge.Vertexes[-1].Point.z) > 1e-9
        ]
        features.feature_fillet(
            self.registry,
            doc=self.handle,
            body="Body",
            base=base,
            name="Corners",
            edges=[sub(base, name) for name in vertical],
            radius=mm(2.0),
            recompute=False,
        )
        scratch = tempfile.mkdtemp(prefix="fcb-fillet-")
        self.addCleanup(shutil.rmtree, scratch, True)
        path = os.path.join(scratch, "fillet.FCStd")
        touched = "Touched" in self.document().getObject("Corners").State

        # Act
        self.registry.document_save(self.handle, path)
        self.registry.document_close(self.handle)
        opened = self.registry.document_open(path)
        self.handle = opened["structured_content"]["doc"]
        members = self.registry.with_document(
            self.handle, lambda h, _d: self.registry.unverified(h)
        )
        closed = _box(self.registry, self.handle, "BoxAfter", recompute=True)
        after = self.registry.with_document(self.handle, lambda h, _d: self.registry.unverified(h))

        # Assert
        self.assertTrue(touched)
        self.assertIn("Corners", members)
        self.assertEqual(closed["status"], "OK", closed.get("detail"))
        self.assertNotIn("Corners", after)
        self.assertIn(unverified.CLOSE_TRANSACTION_NAME, list(self.document().UndoNames))


class DeferredPropertyRollbackTest(_Fixture):
    def test_should_not_report_a_verified_rollback_when_the_abort_restored_nothing(self):
        # Arrange
        _box(self.registry, self.handle, "BoxA", recompute=True)

        def op(document):
            document.BoxA.Label = "Renamed"
            raise RuntimeError("planted op failure")

        # Act
        with abort_restores_nothing(self.registry, self.handle):
            wrapped = self.document()
            restored, envelope = transaction.run_mutation(
                wrapped, self.handle, "planted", op, recompute=False
            )

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(block["rollback_proven"], "rolled_back_via_snapshot")
        self.assertEqual(restored.BoxA.Label, "BoxA")

    def test_should_rejoin_a_restored_touched_object_to_the_set_when_a_deferred_edit_rolls_back(
        self,
    ):
        # Arrange
        _box(self.registry, self.handle, "BoxA", recompute=False)
        self.registry.with_document(
            self.handle, lambda h, _d: self.registry.clear_unverified(h, ["BoxA"])
        )
        calls = []
        real = features._part_primitive_values

        def fail_in_the_op(kind, given):
            calls.append(kind)
            if len(calls) > 1:
                raise RuntimeError("planted op failure")
            return real(kind, given)

        # Act
        with mock.patch.object(features, "_part_primitive_values", fail_in_the_op):
            envelope = _box(self.registry, self.handle, "BoxB", recompute=False)

        # Assert
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"])
        self.assertEqual(self.members(), ["BoxA"])


class GateOrderTest(_Fixture):
    def test_should_take_the_rollback_baseline_after_the_close_when_a_recomputing_edit_fails(self):
        # Arrange
        features.feature_part_primitive(
            self.registry,
            doc=self.handle,
            kind="sphere",
            name="SphA",
            radius=mm(5),
            recompute=False,
        )
        calls = []
        real = features._part_primitive_values

        def fail_in_the_op(kind, given):
            calls.append(kind)
            if len(calls) > 1:
                raise RuntimeError("planted op failure")
            return real(kind, given)

        # Act
        with mock.patch.object(features, "_part_primitive_values", fail_in_the_op):
            envelope = _box(self.registry, self.handle, "BoxB", recompute=True)

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertEqual(
            block["fingerprint_before"]["digest"], block["fingerprint_after"]["digest"]
        )


class PadFixtureTest(_FeatureFixture):
    def defer_a_pad(self):
        body = self.empty_body()
        self.rect_sketch(body, "Sk", 0, 0, 10, 10)
        features.feature_pad(
            self.registry,
            doc=self.handle,
            body="Body",
            profile="Sk",
            name="PadA",
            length=mm(5),
            recompute=False,
        )

    def members(self):
        return self.registry.with_document(self.handle, lambda h, _d: self.registry.unverified(h))

    def test_should_commit_the_close_transaction_when_the_checks_fail(self):
        # Arrange
        self.defer_a_pad()
        features.feature_part_primitive(
            self.registry,
            doc=self.handle,
            kind="box",
            name="BoxE",
            length=mm(10),
            width=mm(10),
            height=mm(10),
            recompute=False,
        )
        self.document().getObject("BoxE").Length = 0

        # Act
        refusal = self.registry.with_document(
            self.handle, lambda h, d: unverified.close_unverified(self.registry, h, d)
        )

        # Assert
        self.assertEqual(refusal["detail"]["code"], "unverified.close_failed")
        self.assertIn(unverified.CLOSE_TRANSACTION_NAME, list(self.document().UndoNames))

    def test_should_empty_the_set_when_the_undo_recompute_rebuilds_every_member_clean(self):
        # Arrange
        self.defer_a_pad()
        features.feature_part_primitive(
            self.registry,
            doc=self.handle,
            kind="box",
            name="BoxB",
            length=mm(10),
            width=mm(10),
            height=mm(10),
            recompute=False,
        )

        # Act
        envelope = self.registry.document_undo(self.handle)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope.get("detail"))
        self.assertEqual(envelope["structured_content"]["unverified"], [])
        self.assertEqual(self.members(), [])


if __name__ == "__main__":
    unittest.main()
