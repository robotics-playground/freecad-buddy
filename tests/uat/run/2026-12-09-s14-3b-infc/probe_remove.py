import os, sys
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
d = App.newDocument("r")
d.openTransaction("setup"); a = d.addObject("Part::Box", "A"); d.commitTransaction()
say("1 undo", d.UndoNames, "pending", d.HasPendingTransaction, "active", App.getActiveTransaction())
d.removeObject("A")
say("2 after bare removeObject: undo", d.UndoNames, "pending", d.HasPendingTransaction, "active", App.getActiveTransaction())
d.openTransaction("buddy: op"); n = d.addObject("Part::Box", "N"); 
say("3 after open+add: undo", d.UndoNames, "pending", d.HasPendingTransaction, "objs", [o.Name for o in d.Objects])
d.commitTransaction()
say("4 after commit: undo", d.UndoNames, "pending", d.HasPendingTransaction, "objs", [o.Name for o in d.Objects], "active", App.getActiveTransaction())
out.close(); os._exit(0)
