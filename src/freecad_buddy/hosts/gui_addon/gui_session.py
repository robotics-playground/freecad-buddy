"""``GuiSessionPort`` for the GUI addon: the human's selection, Model tree and modified flag.

Serves the freeze tools (AD-38) and the AD-5 bracket's restore after a proven rollback (D-4).
FreeCADGui and Qt stay in this ring (AD-1). Everything runs on the Qt main thread inside one
call, so the tree is restored with no deferred timer: on FreeCAD 26.3 the tree expands and scrolls
to an object in error while the error exists, which is only during the call.
"""

from __future__ import annotations

from dataclasses import dataclass

_MODEL_TREE_CLASS = "Gui::TreeWidget"


@dataclass(frozen=True)
class _SessionState:
    document: str
    # (DocumentName, ObjectName, [(sub-element name, pick point or None)]); "" is the whole object
    selection: list[tuple[str, str, list[tuple[str, tuple[float, float, float] | None]]]]
    modified: bool | None
    # (tree widget, paths of its expanded rows, vertical scroll value)
    trees: list[tuple[object, set[str], int]]


class GuiSession:
    """Reads and writes the GUI state through ``FreeCADGui``; conforms to ``GuiSessionPort``."""

    def capture(self, document: object) -> object:
        import FreeCADGui

        selection = [
            (entry.DocumentName, entry.ObjectName, _picks(entry))
            for entry in FreeCADGui.Selection.getCompleteSelection(0)
        ]
        trees = [
            (tree, _expanded_rows(tree), tree.verticalScrollBar().value())
            for tree in _model_trees(FreeCADGui)
        ]
        modified = _modified(FreeCADGui, document.Name)
        return _SessionState(document.Name, selection, modified, trees)

    def restore(self, state: object, document: object, modified: bool) -> None:
        import FreeCADGui

        FreeCADGui.Selection.clearSelection()
        for document_name, object_name, picks in state.selection:
            if document_name == state.document:
                document_name = document.Name
            for sub_name, point in picks:
                try:
                    FreeCADGui.Selection.addSelection(
                        document_name, object_name, sub_name, *(point or ())
                    )
                except Exception:  # noqa: BLE001 - that document or object is gone
                    pass
        for tree, expanded, scroll in state.trees:
            for index in range(tree.topLevelItemCount()):
                _expand_rows(tree.topLevelItem(index), "", expanded)
            tree.doItemsLayout()
            tree.verticalScrollBar().setValue(scroll)
        if modified and state.modified is False:
            gui_document = _gui_document(FreeCADGui, document.Name)
            if gui_document is not None:
                gui_document.Modified = False

    def task_dialog_open(self) -> bool:
        import FreeCADGui

        return bool(FreeCADGui.Control.activeDialog())

    def select_only(self, document: object, names: list[str]) -> None:
        import FreeCADGui

        FreeCADGui.Selection.clearSelection()
        for name in names:
            FreeCADGui.Selection.addSelection(document.Name, name)

    def run_command(self, name: str) -> None:
        import FreeCADGui

        FreeCADGui.runCommand(name)


def _picks(entry: object) -> list[tuple[str, tuple[float, float, float] | None]]:
    """Each selected sub-element with the point it was picked at, when FreeCAD gives one.

    ``PickedPoints`` holds one point per entry of ``SubElementNames``; a whole-object entry has
    no sub-element name. Without an aligned point list the sub-elements come back unpointed.
    """
    sub_names = list(entry.SubElementNames) or [""]
    points = list(getattr(entry, "PickedPoints", ()) or ())
    if len(points) != len(sub_names):
        return [(sub_name, None) for sub_name in sub_names]
    return [
        (sub_name, (float(point.x), float(point.y), float(point.z)))
        for sub_name, point in zip(sub_names, points)
    ]


def _model_trees(gui: object) -> list[object]:
    """The visible Model trees. A task panel can show a plain ``QTreeWidget`` too."""
    from PySide import QtWidgets

    return [
        tree
        for tree in gui.getMainWindow().findChildren(QtWidgets.QTreeWidget)
        if tree.metaObject().className() == _MODEL_TREE_CLASS and tree.isVisible()
    ]


def _expanded_rows(tree: object) -> set[str]:
    """Paths of the expanded rows, descending only into expanded rows.

    A capture runs before every GUI mutation, and a full walk of a 120-180 object tree is costly.
    """
    expanded: set[str] = set()

    def walk(item: object, parent_path: str) -> None:
        if not item.isExpanded():
            return
        path = f"{parent_path}/{item.text(0)}"
        expanded.add(path)
        for index in range(item.childCount()):
            walk(item.child(index), path)

    for index in range(tree.topLevelItemCount()):
        walk(tree.topLevelItem(index), "")
    return expanded


def _expand_rows(item: object, parent_path: str, expanded: set[str]) -> None:
    """Set each reachable row's expansion to the saved one.

    A row the op expanded hangs below an expanded one, so the walk reaches it. A saved row is
    expanded even with no children yet: FreeCAD fills a row's children only when it expands.
    """
    path = f"{parent_path}/{item.text(0)}"
    was_expanded = item.isExpanded()
    should_expand = path in expanded
    if was_expanded != should_expand:
        item.setExpanded(should_expand)
    if not (was_expanded or should_expand):
        return
    for index in range(item.childCount()):
        _expand_rows(item.child(index), path, expanded)


def _gui_document(gui: object, name: str) -> object | None:
    try:
        return gui.getDocument(name)
    except Exception:  # noqa: BLE001 - no GUI document for that name (closed)
        return None


def _modified(gui: object, name: str) -> bool | None:
    gui_document = _gui_document(gui, name)
    return None if gui_document is None else bool(gui_document.Modified)
