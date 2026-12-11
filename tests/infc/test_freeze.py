"""In-FreeCAD tests for ``feature_freeze`` / ``feature_unfreeze`` and the rollback GUI restore.

Run via ``FreeCADCmd tests/run_tests.py``. FreeCADCmd has no ``FreeCADGui``, so a stand-in port
plays the GUI session: it records each call, and its ``run_command`` toggles the freeze bit the
only way FreeCAD's Python allows without the GUI, through a patched reload of the document.
"""

import os
import re
import zipfile

import FreeCAD as App

from freecad_buddy.usecases import features, freeze, queries, shim, transaction, verify
from freecad_buddy.usecases.documents import ValidationError
from infc.test_feature_tools import mm
from infc.test_stale_warnings import _StaleFixture


class _ReloadingPort:
    """A ``GuiSessionPort`` stand-in that records calls and toggles a freeze through a reload.

    FreeCAD exposes no Python call that sets or clears the freeze bit, so ``run_command`` saves a
    copy, flips ``Freeze="1"`` on each selected object in its ``Document.xml``, loads the copy into
    the same document, and touches each object it unfroze, as ``DocumentObject::unfreeze`` does.
    """

    def __init__(self, scratch):
        self.calls = []
        self._scratch = scratch
        self._selected = (None, [])

    def task_dialog_open(self):
        return False

    def capture(self, document):
        self.calls.append(("capture", document.Name))
        return "state-before"

    def restore(self, state, document, modified):
        self.calls.append(("restore", state, modified))

    def select_only(self, document, names):
        self.calls.append(("select_only", list(names)))
        self._selected = (document, list(names))

    def run_command(self, name):
        self.calls.append(("run_command", name))
        document, names = self._selected
        was_frozen = {name: shim.is_frozen(document.getObject(name)) for name in names}
        saved = os.path.join(self._scratch, "toggle.FCStd")
        patched = os.path.join(self._scratch, "toggle-patched.FCStd")
        document.saveCopy(saved)
        with zipfile.ZipFile(saved) as source, zipfile.ZipFile(patched, "w") as target:
            for item in source.infolist():
                data = source.read(item.filename)
                if item.filename == "Document.xml":
                    data = _toggled_xml(data.decode("utf-8"), was_frozen).encode("utf-8")
                target.writestr(item, data)
        file_name = document.FileName
        document.load(patched)
        document.FileName = file_name
        for name, frozen in was_frozen.items():
            if frozen:
                document.getObject(name).touch()


def _toggled_xml(text, was_frozen):
    for name, frozen in was_frozen.items():
        if frozen:
            text, count = re.subn(rf'(<Object [^>]*name="{name}" [^>]*?)Freeze="1" ', r"\1", text)
        else:
            text, count = re.subn(rf'(<Object [^>]*name="{name}" )', r'\1Freeze="1" ', text)
        assert count == 1, f"no Object tag to toggle for {name}"
    return text


class _FreezeFixture(_StaleFixture):
    def setUp(self):
        super().setUp()
        self.port = _ReloadingPort(self._scratch)

    def undo_names(self):
        return list(self.document().UndoNames)


class FreezeStateTest(_FreezeFixture):
    def test_should_read_frozen_and_run_no_command_when_a_frozen_object_is_frozen_again(self):
        # Arrange
        self.recomputed_box("A")
        self.freeze_on_reopen("Part::Box", "A")
        undo_before = self.undo_names()

        # Act
        envelope = freeze.feature_freeze(self.registry, self.port, doc=self.handle, objects=["A"])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope)
        self.assertEqual(
            envelope["structured_content"]["objects"],
            [{"name": "A", "state": "frozen", "status": None, "toggled": False}],
        )
        self.assertEqual(envelope["structured_content"]["frozen"], ["A"])
        self.assertEqual(self.port.calls, [])
        self.assertEqual(self.undo_names(), undo_before)

    def test_should_call_the_port_with_only_that_name_and_join_the_set_when_it_is_unfrozen(self):
        # Arrange
        self.recomputed_box("A")
        self.recomputed_box("B")
        self.freeze_on_reopen("Part::Box", "A")

        # Act
        envelope = freeze.feature_unfreeze(
            self.registry, self.port, doc=self.handle, objects=["A", "B"]
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope)
        self.assertEqual(
            self.port.calls,
            [
                ("capture", self.document().Name),
                ("select_only", ["A"]),
                ("run_command", "Std_ToggleFreeze"),
                ("restore", "state-before", False),
            ],
        )
        entries = {entry["name"]: entry for entry in envelope["structured_content"]["objects"]}
        self.assertEqual(entries["A"]["state"], "unfrozen")
        self.assertTrue(entries["A"]["toggled"])
        self.assertFalse(entries["B"]["toggled"])
        self.assertEqual(envelope["structured_content"]["frozen"], [])
        self.assertEqual(envelope["structured_content"]["unverified"], ["A"])
        self.assertEqual(self.members(), ["A"])

    def test_should_rebuild_and_leave_the_set_when_the_unfrozen_object_is_recomputed(self):
        # Arrange
        self.recomputed_box("A")
        self.freeze_on_reopen("Part::Box", "A")
        freeze.feature_unfreeze(self.registry, self.port, doc=self.handle, objects=["A"])

        # Act
        envelope = self.registry.document_recompute(self.handle)

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope)
        self.assertEqual(self.members(), [])
        self.assertNotIn("Touched", self.document().getObject("A").State)

    def test_should_report_the_error_and_leave_the_selection_and_undo_when_it_is_in_error(self):
        # Arrange
        self.recomputed_box("E")
        self.break_box("E")
        self.document().recompute()
        undo_before = self.undo_names()

        # Act
        envelope = freeze.feature_freeze(self.registry, self.port, doc=self.handle, objects=["E"])

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope)
        entry = envelope["structured_content"]["objects"][0]
        self.assertEqual(entry["state"], "error")
        self.assertFalse(entry["toggled"])
        self.assertTrue(entry["status"])
        self.assertNotEqual(entry["status"], "Freezed")
        self.assertEqual(self.port.calls, [])
        self.assertEqual(self.undo_names(), undo_before)

    def test_should_refuse_and_leave_the_selection_and_undo_when_a_name_is_unknown(self):
        # Arrange
        self.recomputed_box("A")
        undo_before = self.undo_names()

        # Act
        act = lambda: freeze.feature_freeze(  # noqa: E731
            self.registry, self.port, doc=self.handle, objects=["A", "Nope"]
        )

        # Assert
        with self.assertRaisesRegex(ValidationError, "Nope"):
            act()
        self.assertEqual(self.port.calls, [])
        self.assertEqual(self.undo_names(), undo_before)
        self.assertFalse(shim.is_frozen(self.document().getObject("A")))


class RollbackRestoreTest(_FreezeFixture):
    def setUp(self):
        super().setUp()
        self._previous = transaction.set_gui_session(None)

    def tearDown(self):
        transaction.set_gui_session(self._previous)
        super().tearDown()

    def failed_edit(self):
        return features.feature_set_parameters(
            self.registry, doc=self.handle, feature="A", parameters={"Length": mm(0)}
        )

    def test_should_roll_back_by_proof_when_the_headless_bracket_has_no_gui_session(self):
        # Arrange
        self.recomputed_box("A")

        # Act
        envelope = self.failed_edit()

        # Assert
        block = envelope["structured_content"]["mutation"]
        self.assertTrue(block["rolled_back"], envelope)
        self.assertEqual(block["rollback_proven"], "rolled_back_verified")
        self.assertEqual(self.document().getObject("A").Length.Value, 10.0)

    def test_should_capture_and_restore_with_modified_when_the_rollback_is_proven(self):
        # Arrange
        self.recomputed_box("A")
        transaction.set_gui_session(self.port)

        # Act
        envelope = self.failed_edit()

        # Assert
        self.assertTrue(envelope["structured_content"]["mutation"]["rolled_back"], envelope)
        self.assertEqual(
            self.port.calls,
            [("capture", self.document().Name), ("restore", "state-before", True)],
        )

    def test_should_capture_only_when_the_edit_commits(self):
        # Arrange
        self.recomputed_box("A")
        transaction.set_gui_session(self.port)

        # Act
        envelope = features.feature_set_parameters(
            self.registry, doc=self.handle, feature="A", parameters={"Length": mm(20)}
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope)
        self.assertEqual(self.port.calls, [("capture", self.document().Name)])


class FrozenReadersTest(_FreezeFixture):
    """A frozen, healthy object reads as frozen in every status reader, never as an error."""

    def frozen_fuse(self):
        """``Fuse`` of boxes ``C`` and ``D`` (D shifted 5 mm), saved frozen and reopened."""
        self.recomputed_box("C")
        self.recomputed_box("D")
        document = self.document()
        document.getObject("D").Placement.Base = App.Vector(5, 0, 0)
        fuse = document.addObject("Part::Fuse", "Fuse")
        fuse.Base = document.getObject("C")
        fuse.Tool = document.getObject("D")
        document.recompute()
        self.freeze_on_reopen("Part::Fuse", "Fuse")
        self.assertTrue(shim.is_frozen(self.document().getObject("Fuse")))

    def test_should_report_frozen_and_no_error_when_query_object_reads_a_frozen_object(self):
        # Arrange
        self.frozen_fuse()

        # Act
        envelope = queries.query_object(self.registry, doc=self.handle, object="Fuse")

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope)
        self.assertIsNone(envelope["structured_content"]["error"])
        self.assertTrue(envelope["structured_content"]["frozen"])

    def test_should_mark_frozen_and_name_no_error_when_the_tree_shows_a_frozen_object(self):
        # Arrange
        self.frozen_fuse()

        # Act
        envelope = queries.query_tree_summary(self.registry, doc=self.handle)

        # Assert
        lines = envelope["text_blocks"][0].splitlines()
        fuse_line = next(line for line in lines if " Fuse" in line)
        self.assertIn("~frozen", fuse_line)
        self.assertNotIn("!", fuse_line)
        self.assertNotIn("Freezed", envelope["text_blocks"][0])

    def test_should_commit_and_leave_the_fuse_unbuilt_when_an_input_of_a_frozen_fuse_changes(self):
        # Arrange
        self.frozen_fuse()
        volume_before = self.document().getObject("Fuse").Shape.Volume

        # Act
        envelope = features.feature_set_parameters(
            self.registry, doc=self.handle, feature="C", parameters={"Length": mm(20)}
        )

        # Assert
        self.assertEqual(envelope["status"], "OK", envelope)
        mutation = envelope["structured_content"]["mutation"]
        self.assertTrue(mutation["post_verify"]["passed"], mutation)
        self.assertNotIn("Fuse", [entry["name"] for entry in mutation["changed"]])
        self.assertEqual(mutation["frozen"], ["Fuse"])
        self.assertTrue(shim.is_frozen(self.document().getObject("Fuse")))
        self.assertAlmostEqual(self.document().getObject("Fuse").Shape.Volume, volume_before, 6)

    def test_should_pass_when_the_document_recompute_and_verify_recompute_meet_a_frozen_fuse(self):
        # Arrange
        self.frozen_fuse()
        features.feature_set_parameters(
            self.registry, doc=self.handle, feature="C", parameters={"Length": mm(20)}
        )

        # Act
        recomputed = self.registry.document_recompute(self.handle)
        verified = verify.verify_recompute(self.registry, doc=self.handle)

        # Assert
        self.assertEqual(recomputed["status"], "OK", recomputed)
        self.assertEqual(recomputed["structured_content"]["errors"], [])
        self.assertEqual(verified["status"], "OK", verified)
