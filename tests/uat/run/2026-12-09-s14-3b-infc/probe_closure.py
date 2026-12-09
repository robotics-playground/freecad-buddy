import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_feature_expressions as t
    c = t.ClosureTest("test_Should_report_the_recorded_step_When_a_no_change_call_runs_on_touched_objects"); c.setUp()
    c.set_expressions(t.bind("Box", "Length", "Params.width * 2"))
    d = c.document()
    d.openTransaction("user edit"); c.live("Params").tilt = 45.0; d.commitTransaction()
    say("before call: undo", d.UndoNames, "Box", c.live("Box").State, "Params", c.live("Params").State)
    env = c.set_expressions(t.bind("Box", "Length", "Params.width*2"))
    say("after call: status", env["status"], "undo", d.UndoNames, "steps", env["structured_content"].get("undo_steps"), "Box", c.live("Box").State)
    c.live("Params").tilt = 50.0
    say("after bare write (no txn): undo", d.UndoNames, "pending", d.HasPendingTransaction, "Box", c.live("Box").State, "Params", c.live("Params").State)
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
