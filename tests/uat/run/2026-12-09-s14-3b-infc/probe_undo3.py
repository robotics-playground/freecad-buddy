import FreeCAD as App, os
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
def fresh():
    for n in list(App.listDocuments()): App.closeDocument(n)
    A = App.newDocument("A"); B = App.newDocument("B")
    a = A.addObject("Part::Box", "Box"); A.recompute(); b = B.addObject("Part::Box", "Box"); B.recompute()
    return A, B, a, b
for label in ("i: open doc then app", "ii: app then open doc", "iii: app only"):
    A, B, a, b = fresh()
    if label.startswith("i:"):
        A.openTransaction("S"); App.setActiveTransaction("S")
    elif label.startswith("ii"):
        App.setActiveTransaction("S"); A.openTransaction("S")
    else:
        App.setActiveTransaction("S")
    a.Width = 5; b.Height = 6
    say(label, "| during: active", App.getActiveTransaction(), "A pend", A.HasPendingTransaction, "B pend", B.HasPendingTransaction)
    A.commitTransaction()
    App.closeActiveTransaction(False)
    say(label, "| after: A", A.UndoNames, A.UndoCount, "B", B.UndoNames, B.UndoCount, "active", App.getActiveTransaction())
out.close(); os._exit(0)
