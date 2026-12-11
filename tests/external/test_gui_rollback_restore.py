"""The AD-5 bracket gives the GUI state back only after a proven rollback (D-4), on a fake document.

``batch_fake`` stubs what reads FreeCAD; the bracket runs as shipped. A recording port stands in
for the GUI session the addon installs with ``transaction.set_gui_session``.
"""

from __future__ import annotations

import batch_fake
import gui_fake
import pytest

from freecad_buddy.hosts.gui_addon.gui_session import GuiSession
from freecad_buddy.usecases import transaction


class _RecordingPort:
    def __init__(self, document=None, capture_raises: bool = False) -> None:
        self.calls: list[tuple] = []
        self._document = document
        self._capture_raises = capture_raises

    def task_dialog_open(self):
        return False

    def capture(self, document):
        if self._capture_raises:
            raise RuntimeError("no main window")
        open_transaction = getattr(self._document, "_tx", None) if self._document else None
        self.calls.append(("capture", document.Name, open_transaction))
        return "state-before"

    def restore(self, state, document, modified):
        self.calls.append(("restore", state, modified))
        self.restored_to = document.Name

    def select_only(self, document, names):
        self.calls.append(("select_only", names))

    def run_command(self, name):
        self.calls.append(("run_command", name))


@pytest.fixture(autouse=True)
def _fake_freecad(monkeypatch):
    batch_fake.install(monkeypatch)
    previous = transaction.set_gui_session(None)
    yield
    transaction.set_gui_session(previous)


def _failing_op(document):
    document.addObject("Part::Box", "Broken")
    raise RuntimeError("Length too small")


def _passing_op(document):
    document.addObject("Part::Box", "Box")
    return ["Box"]


def _run(document, op):
    return transaction.run_mutation(document, "h", "edit", op, fp_before=batch_fake.FP)


def test_Should_capture_before_the_transaction_and_restore_When_the_rollback_is_proven():
    # Arrange
    document = batch_fake.Doc(["Pad"])
    port = _RecordingPort(document)
    transaction.set_gui_session(port)

    # Act
    _, envelope = _run(document, _failing_op)

    # Assert
    block = envelope["structured_content"]["mutation"]
    assert block["rolled_back"] is True
    assert block["rollback_proven"] == "rolled_back_verified"
    assert port.calls == [("capture", "D", None), ("restore", "state-before", True)]


def test_Should_restore_onto_the_reopened_document_When_the_rollback_is_proven_by_snapshot(
    monkeypatch,
):
    # Arrange
    document = batch_fake.Doc(["Pad"])
    reopened = batch_fake.Doc(["Pad"])
    reopened.Name = "FCB_TMP_snap_1"
    gui = gui_fake.install(monkeypatch, ["D", "other"], [])
    gui.Selection.entries = [("D", "Pad", ""), ("other", "B", "")]
    transaction.set_gui_session(GuiSession())

    def reopen(_doc, *_args):
        del gui.documents["D"]
        gui.documents["FCB_TMP_snap_1"] = gui_fake.GuiDocument()
        gui.documents["FCB_TMP_snap_1"].Modified = True
        gui.Selection.entries = []
        return reopened, "rolled_back_via_snapshot", batch_fake.FP

    monkeypatch.setattr(transaction, "_prove_rollback", reopen)

    # Act
    returned, envelope = _run(document, _failing_op)

    # Assert
    assert returned is reopened
    assert envelope["structured_content"]["mutation"]["rollback_proven"] == (
        "rolled_back_via_snapshot"
    )
    assert gui.Selection.entries == [("FCB_TMP_snap_1", "Pad", ""), ("other", "B", "")]
    assert gui.documents["FCB_TMP_snap_1"].Modified is False


def test_Should_not_restore_When_the_mutation_commits():
    # Arrange
    document = batch_fake.Doc(["Pad"])
    port = _RecordingPort(document)
    transaction.set_gui_session(port)

    # Act
    _, envelope = _run(document, _passing_op)

    # Assert
    assert envelope["status"] == "OK"
    assert [call[0] for call in port.calls] == ["capture"]


def test_Should_not_restore_When_the_rollback_is_not_proven(monkeypatch):
    # Arrange
    document = batch_fake.Doc(["Pad"])
    port = _RecordingPort(document)
    transaction.set_gui_session(port)

    def unproven(doc, *_args):
        raise transaction.RollbackNotProven("not proven", doc, batch_fake.FP)

    monkeypatch.setattr(transaction, "_prove_rollback", unproven)

    # Act
    _, envelope = _run(document, _failing_op)

    # Assert
    assert envelope["status"] == "SPEC_FAILED"
    assert envelope["structured_content"]["mutation"]["rolled_back"] is False
    assert [call[0] for call in port.calls] == ["capture"]


def test_Should_roll_back_unchanged_When_the_host_has_no_gui_session():
    # Arrange
    document = batch_fake.Doc(["Pad"])

    # Act
    _, envelope = _run(document, _failing_op)

    # Assert
    block = envelope["structured_content"]["mutation"]
    assert block["rolled_back"] is True
    assert document.getObject("Broken") is None


def test_Should_still_roll_back_When_the_gui_state_cannot_be_read():
    # Arrange
    document = batch_fake.Doc(["Pad"])
    port = _RecordingPort(document, capture_raises=True)
    transaction.set_gui_session(port)

    # Act
    _, envelope = _run(document, _failing_op)

    # Assert
    assert envelope["structured_content"]["mutation"]["rolled_back"] is True
    assert port.calls == []
