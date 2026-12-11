"""``GuiSession`` against fake ``FreeCADGui`` and ``PySide`` modules (no FreeCAD).

The fakes model what the 26.3 probe saw on the drawer copy: a failed edit expands one Model tree
row, scrolls the tree and sets the GUI ``Modified`` flag, and the restore must put all three back.
"""

from __future__ import annotations

import types

import gui_fake
import pytest

from freecad_buddy.contracts import GuiSessionPort
from freecad_buddy.hosts.gui_addon.gui_session import GuiSession


@pytest.fixture
def gui(monkeypatch):
    """Document ``drawer``: row ``/drawer`` expanded, its body row ``/drawer/drawer`` collapsed."""
    body = gui_fake.Item("drawer", [gui_fake.Item("duct_pilot")])
    tree = gui_fake.Tree([gui_fake.Item("drawer", [body], expanded=True)])
    module = gui_fake.install(monkeypatch, ["drawer", "other"], [tree])
    module.tree = tree
    module.body = body
    return module


def _document(name="drawer"):
    return types.SimpleNamespace(Name=name)


def _fail_an_edit(gui):
    gui.body.expanded = True
    gui.tree.scroll.position = 25
    gui.documents["drawer"].Modified = True
    gui.Selection.entries = [("drawer", "duct_pilot", "")]


def test_Should_conform_to_the_port_When_checked():
    # Arrange
    target = GuiSession()

    # Act
    conforms = isinstance(target, GuiSessionPort)

    # Assert
    assert conforms


def test_Should_put_back_selection_tree_and_modified_When_restored_with_modified(gui):
    # Arrange
    target = GuiSession()
    gui.Selection.entries = [("other", "B", "Face1"), ("drawer", "duct_cover", "")]
    gui.tree.scroll_range = 100
    gui.tree.scroll.position = 40
    state = target.capture(_document())
    _fail_an_edit(gui)
    gui.tree.scroll_range = 0

    # Act
    target.restore(state, _document(), modified=True)

    # Assert
    assert gui.Selection.entries == [("other", "B", "Face1"), ("drawer", "duct_cover", "")]
    assert gui.body.expanded is False
    assert gui.tree.scroll.position == 40
    assert gui.documents["drawer"].Modified is False


def test_Should_keep_modified_When_restored_without_modified(gui):
    # Arrange
    target = GuiSession()
    state = target.capture(_document())
    _fail_an_edit(gui)

    # Act
    target.restore(state, _document(), modified=False)

    # Assert
    assert gui.documents["drawer"].Modified is True
    assert gui.body.expanded is False


def test_Should_never_set_modified_When_the_document_was_already_modified(gui):
    # Arrange
    target = GuiSession()
    gui.documents["drawer"].Modified = True
    state = target.capture(_document())

    # Act
    target.restore(state, _document(), modified=True)

    # Assert
    assert gui.documents["drawer"].Modified is True


def test_Should_write_selection_and_modified_to_the_reopened_document_When_its_name_changed(
    gui,
):
    # Arrange
    target = GuiSession()
    gui.Selection.entries = [("other", "B", ""), ("drawer", "duct_cover", "")]
    state = target.capture(_document())
    gui.documents["FCB_TMP_snap_1"] = gui_fake.GuiDocument()
    gui.documents["FCB_TMP_snap_1"].Modified = True
    del gui.documents["drawer"]
    gui.Selection.entries = []

    # Act
    target.restore(state, _document("FCB_TMP_snap_1"), modified=True)

    # Assert
    assert gui.Selection.entries == [("other", "B", ""), ("FCB_TMP_snap_1", "duct_cover", "")]
    assert gui.documents["FCB_TMP_snap_1"].Modified is False


def test_Should_skip_a_selected_object_When_its_document_is_gone(gui):
    # Arrange
    target = GuiSession()
    gui.Selection.entries = [("other", "B", ""), ("drawer", "duct_cover", "")]
    state = target.capture(_document())
    del gui.documents["other"]

    # Act
    target.restore(state, _document(), modified=True)

    # Assert
    assert gui.Selection.entries == [("drawer", "duct_cover", "")]


def test_Should_ignore_a_tree_that_is_not_the_model_tree_When_capturing(monkeypatch):
    # Arrange
    panel_row = gui_fake.Item("panel", [gui_fake.Item("leaf")], expanded=False)
    panel = gui_fake.Tree([panel_row], class_name="QTreeWidget")
    gui_fake.install(monkeypatch, ["drawer"], [panel])
    target = GuiSession()
    state = target.capture(_document())
    panel_row.expanded = True

    # Act
    target.restore(state, _document(), modified=True)

    # Assert
    assert panel_row.expanded is True


def test_Should_not_enter_a_collapsed_row_When_capturing(gui):
    # Arrange
    target = GuiSession()

    # Act
    target.capture(_document())

    # Assert
    assert gui.body.child_reads == 0


def test_Should_expand_a_saved_row_with_no_children_yet_When_restoring(gui):
    # Arrange
    target = GuiSession()
    gui.body.expanded = True
    state = target.capture(_document())
    gui.body.expanded = False
    gui.body.children = []

    # Act
    target.restore(state, _document(), modified=True)

    # Assert
    assert gui.body.expanded is True


def test_Should_collapse_a_row_the_op_expanded_below_it_When_restoring(gui):
    # Arrange
    target = GuiSession()
    pilot = gui.body.children[0]
    pilot.children = [gui_fake.Item("Sketch")]
    state = target.capture(_document())
    gui.body.expanded = True
    pilot.expanded = True

    # Act
    target.restore(state, _document(), modified=True)

    # Assert
    assert gui.body.expanded is False
    assert pilot.expanded is False


def test_Should_select_exactly_the_names_in_the_document_When_select_only_runs(gui):
    # Arrange
    target = GuiSession()
    gui.Selection.entries = [("other", "B", "Face1")]

    # Act
    target.select_only(_document(), ["F", "G"])

    # Assert
    assert gui.Selection.entries == [("drawer", "F", ""), ("drawer", "G", "")]


def test_Should_run_the_command_by_name_When_run_command_is_called(gui):
    # Arrange
    target = GuiSession()

    # Act
    target.run_command("Std_ToggleFreeze")

    # Assert
    assert gui.runs == ["Std_ToggleFreeze"]


def test_Should_put_back_the_pick_point_When_a_face_was_picked_at_a_point(gui):
    # Arrange
    target = GuiSession()
    gui.Selection.entries = [
        ("other", "B", "Face1", (1.5, 2.0, 10.0)),
        ("drawer", "duct_cover", ""),
    ]
    state = target.capture(_document())
    gui.Selection.clearSelection()

    # Act
    target.restore(state, _document(), modified=False)

    # Assert
    assert gui.Selection.entries == [
        ("other", "B", "Face1", (1.5, 2.0, 10.0)),
        ("drawer", "duct_cover", ""),
    ]


def test_Should_report_an_open_task_dialog_When_the_human_edits_an_object(gui):
    # Arrange
    target = GuiSession()
    closed = target.task_dialog_open()
    gui.dialog = "Pad parameters"

    # Act
    open_now = target.task_dialog_open()

    # Assert
    assert closed is False
    assert open_now is True
