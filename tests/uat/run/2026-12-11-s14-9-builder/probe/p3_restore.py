# Probe 3b: put the Model tree back to the "before" expansion and scroll read by p3_tree.py,
# using QTreeWidgetItem paths; result: number of rows changed.
import json

import FreeCADGui as Gui
from PySide import QtWidgets

data = json.load(open("/repo/tests/uat/run/2026-12-11-s14-9-builder/probe/p3.json"))
want = data[WANT]["trees"][0]  # noqa: F821 - set by the caller
tree = [
    t
    for t in Gui.getMainWindow().findChildren(QtWidgets.QTreeWidget)
    if t.topLevelItemCount() and t.isVisible()
][0]
changed = 0


def visit(item, path):
    global changed
    here = path + "/" + item.text(0)
    should = here in want["expanded"]
    if item.childCount() and item.isExpanded() != should:
        item.setExpanded(should)
        changed += 1
    for i in range(item.childCount()):
        visit(item.child(i), here)


for i in range(tree.topLevelItemCount()):
    visit(tree.topLevelItem(i), "")
tree.verticalScrollBar().setValue(want["scroll"])
result = changed
