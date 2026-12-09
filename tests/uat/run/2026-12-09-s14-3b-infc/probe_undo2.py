import FreeCAD as App
A = App.newDocument("A"); B = App.newDocument("B")
bx = B.addObject("Part::Box", "Box"); B.recompute()
a = A.addObject("Part::Box", "Box"); A.recompute()
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
say("0 B", B.UndoNames, "active", App.getActiveTransaction())
A.openTransaction("script S")
say("1 after A.open: active", App.getActiveTransaction(), "A pend", A.HasPendingTransaction)
bx.Width = 5
say("2 after B write: active", App.getActiveTransaction(), "B pend", B.HasPendingTransaction, "B names", B.UndoNames, "A names", A.UndoNames)
A.commitTransaction()
say("3 after A.commit: active", App.getActiveTransaction(), "B pend", B.HasPendingTransaction, "B names", B.UndoNames, "A names", A.UndoNames)
App.closeActiveTransaction(False)
say("4 after closeActive(False): active", App.getActiveTransaction(), "B pend", B.HasPendingTransaction, "B names", B.UndoNames, B.UndoCount)
# application-level
say("7 setActiveTransaction ->", App.setActiveTransaction("script S3"))
say("8 active", App.getActiveTransaction())
a.Width = 9
bx.Height = 8
say("9 written: active", App.getActiveTransaction(), "A", A.UndoNames, "B", B.UndoNames)
App.closeActiveTransaction(False)
say("10 closed: active", App.getActiveTransaction(), "A", A.UndoNames, "B", B.UndoNames, "A cnt", A.UndoCount, "B cnt", B.UndoCount)
B.undo()
say("11 B undone: Height", bx.Height.Value, B.UndoNames)
out.close()
import os; os._exit(0)
