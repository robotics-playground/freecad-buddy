import sys
sys.path.insert(0, "/repo/src")
import FreeCAD as App
doc = App.newDocument("p")
box = doc.addObject("Part::Box", "Box"); doc.recompute()
def names(): return list(doc.UndoNames)
for label, prop, val in (("L", "Length", 11), ("H", "Height", 12)):
    doc.openTransaction("step " + label); setattr(box, prop, val); doc.recompute(); doc.commitTransaction()
print("A before", names(), doc.UndoCount, doc.UndoMode)
doc.openTransaction("script S")
doc.undo()
print("B after undo in S", names(), doc.UndoCount, "pending", doc.HasPendingTransaction)
doc.commitTransaction()
print("C after commit", names(), doc.UndoCount, "pending", doc.HasPendingTransaction, "Height", box.Height.Value)
# empty transaction case
doc.openTransaction("empty E"); doc.commitTransaction()
print("D empty commit", names(), doc.UndoCount)
doc.UndoMode = 0
print("E UndoMode write", doc.UndoMode, names())
print("F getActiveTransaction", App.getActiveTransaction())
