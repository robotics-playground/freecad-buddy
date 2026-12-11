import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_script_exec_bracket as t
    c = t.UndoStackTest("test_Should_count_one_added_step_When_the_script_undoes_one_and_records_one"); c.setUp()
    c.run_script("doc.Box.Length = 11"); c.run_script("doc.Box.Height = 12")
    say("before", c.undo_names())
    for code in ("doc.undo()\ndoc.Box.Width = 5", "doc.undo()\ndoc.Box.Width = 6", "doc.Box.Width = 7"):
        env = c.run_script(code)
        say(repr(code), "-> steps", env["structured_content"]["undo_steps"], "names", c.undo_names())
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
