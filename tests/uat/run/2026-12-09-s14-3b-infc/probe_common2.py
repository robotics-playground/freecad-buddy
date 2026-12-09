import os, sys, json
import FreeCAD as App
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_feature_part as t
    from freecad_buddy.usecases import verify, features
    case = t.PartBooleanTest("test_Should_leave_the_analytic_volume_When_each_operation_runs_on_two_overlapping_cubes")
    case.setUp()
    for operation in ("cut", "common", "fuse"):
        case.two_cubes()
        env = case.boolean(operation=operation, name=f"R_{operation}")
        doc = case.document()
        say(operation, "status", env["status"], "detail", json.dumps(env["detail"], default=str)[:700], "mut", json.dumps(env["structured_content"].get("mutation"), default=str)[:900])
        say("  objects", [(o.Name, o.State) for o in doc.Objects])
        say("  pre-remove active", App.getActiveTransaction(), "pending", doc.HasPendingTransaction, "undo", doc.UndoNames[:3])
        doc.openTransaction("cleanup")
        for n in (f"R_{operation}", "A", "B"):
            try:
                say("  remove", n, doc.getObject(n) is not None, doc.removeObject(n), "->", [o.Name for o in doc.Objects])
            except BaseException as e:
                say("  remove", n, "EXC", repr(e))
        doc.commitTransaction()
        say("  after cleanup commit active", App.getActiveTransaction(), "pending", doc.HasPendingTransaction, doc.UndoNames[:3])
        [None for n in (f"R_{operation}", "A", "B") if doc.getObject(n)]
except BaseException as exc:
    import traceback; say("EXC", traceback.format_exc())
out.close(); os._exit(0)
