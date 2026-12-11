"""Fake ``FreeCADGui`` and ``PySide`` modules for ``GuiSession`` tests (no FreeCAD, no Qt).

The Model tree reports ``Gui::TreeWidget`` as FreeCAD 26.3 does. Each item counts the reads of
its children, so a test can see which rows a walk entered.
"""

from __future__ import annotations

import sys
import types


class Point:
    def __init__(self, x, y, z):
        self.x, self.y, self.z = x, y, z


class Entry:
    def __init__(self, document, obj, subs, points=None):
        self.DocumentName = document
        self.ObjectName = obj
        self.SubElementNames = subs
        self.PickedPoints = points if points is not None else []


class Selection:
    def __init__(self, documents):
        # (document, object, sub) or, for a pointed pick, (document, object, sub, (x, y, z))
        self.entries: list[tuple] = []
        self._documents = documents

    def getCompleteSelection(self, _resolve):  # noqa: N802 - FreeCAD's name
        grouped: dict[tuple[str, str], list[tuple]] = {}
        for document, obj, sub, *point in self.entries:
            grouped.setdefault((document, obj), []).append((sub, point[0] if point else None))
        entries = []
        for (document, obj), picks in grouped.items():
            named = [(sub, point) for sub, point in picks if sub]
            pointed = all(point is not None for _sub, point in named)
            points = [Point(*point) for _sub, point in named] if named and pointed else None
            entries.append(Entry(document, obj, [sub for sub, _point in named], points))
        return entries

    def clearSelection(self):  # noqa: N802 - FreeCAD's name
        self.entries = []

    def addSelection(self, document, obj, sub="", *point):  # noqa: N802 - FreeCAD's name
        if document not in self._documents:
            raise RuntimeError(f"no document {document}")
        self.entries.append((document, obj, sub, tuple(point)) if point else (document, obj, sub))


class Item:
    def __init__(self, text, children=(), expanded=False):
        self._text = text
        self.children = list(children)
        self.expanded = expanded
        self.child_reads = 0

    def text(self, _column):
        return self._text

    def isExpanded(self):  # noqa: N802 - Qt's name
        return self.expanded

    def setExpanded(self, expanded):  # noqa: N802 - Qt's name
        self.expanded = expanded

    def childCount(self):  # noqa: N802 - Qt's name
        return len(self.children)

    def child(self, index):
        self.child_reads += 1
        return self.children[index]


class ScrollBar:
    def __init__(self, tree):
        self._tree = tree
        self.position = 0

    def value(self):
        return self.position

    def setValue(self, value):  # noqa: N802 - Qt's name
        self.position = min(value, self._tree.scroll_range)


class Tree:
    """``scroll_range`` is stale until ``doItemsLayout`` runs, as in Qt after an expand."""

    def __init__(self, items, class_name="Gui::TreeWidget"):
        self._items = items
        self._class_name = class_name
        self.scroll = ScrollBar(self)
        self.scroll_range = 0

    def metaObject(self):  # noqa: N802 - Qt's name
        return types.SimpleNamespace(className=lambda: self._class_name)

    def isVisible(self):  # noqa: N802 - Qt's name
        return True

    def topLevelItemCount(self):  # noqa: N802 - Qt's name
        return len(self._items)

    def topLevelItem(self, index):  # noqa: N802 - Qt's name
        return self._items[index]

    def verticalScrollBar(self):  # noqa: N802 - Qt's name
        return self.scroll

    def doItemsLayout(self):  # noqa: N802 - Qt's name
        self.scroll_range = 1000


class GuiDocument:
    def __init__(self):
        self.Modified = False


def install(monkeypatch, documents, trees):
    """Install the fakes in ``sys.modules``; return the fake ``FreeCADGui`` module."""
    module = types.SimpleNamespace(
        documents={name: GuiDocument() for name in documents},
        trees=trees,
        runs=[],
        dialog=None,
    )
    module.Selection = Selection(module.documents)
    module.getMainWindow = lambda: types.SimpleNamespace(findChildren=lambda _cls: list(trees))
    module.getDocument = lambda name: module.documents[name]
    module.runCommand = module.runs.append
    module.Control = types.SimpleNamespace(activeDialog=lambda: module.dialog is not None)
    pyside = types.SimpleNamespace(QtWidgets=types.SimpleNamespace(QTreeWidget=object))
    monkeypatch.setitem(sys.modules, "FreeCADGui", module)
    monkeypatch.setitem(sys.modules, "PySide", pyside)
    return module
