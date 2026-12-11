# Probe 3: Model tree state (expanded rows, scroll, current item, selection, Modified) around a
# failed typed edit. exec() with LABEL set; appends {LABEL: state} to probe/p3.json.
import json
import os

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtWidgets

OUT = "/repo/tests/uat/run/2026-12-11-s14-9-builder/probe/p3.json"


def trees():
    return [
        t
        for t in Gui.getMainWindow().findChildren(QtWidgets.QTreeWidget)
        if t.topLevelItemCount() and t.isVisible()
    ]


def walk(item, path, out):
    here = path + "/" + item.text(0)
    if item.isExpanded():
        out.append(here)
    for i in range(item.childCount()):
        walk(item.child(i), here, out)


def state():
    result = []
    for tree in trees():
        expanded = []
        for i in range(tree.topLevelItemCount()):
            walk(tree.topLevelItem(i), "", expanded)
        current = tree.currentItem()
        result.append(
            {
                "name": tree.objectName(),
                "expanded": expanded,
                "scroll": tree.verticalScrollBar().value(),
                "current": current.text(0) if current is not None else None,
                "selected_rows": [i.text(0) for i in tree.selectedItems()],
            }
        )
    return {
        "trees": result,
        "selection": [
            (s.DocumentName, s.ObjectName, list(s.SubElementNames))
            for s in Gui.Selection.getCompleteSelection(0)
        ],
        "modified": {d: Gui.getDocument(d).Modified for d in App.listDocuments()},
        "undo": {d: list(App.getDocument(d).UndoNames) for d in App.listDocuments()},
    }


data = json.load(open(OUT)) if os.path.exists(OUT) else {}
data[LABEL] = state()  # noqa: F821 - set by the caller
with open(OUT, "w") as fh:
    json.dump(data, fh, indent=1)
result = {k: (len(v["trees"][0]["expanded"]) if v["trees"] else None) for k, v in data.items()}
