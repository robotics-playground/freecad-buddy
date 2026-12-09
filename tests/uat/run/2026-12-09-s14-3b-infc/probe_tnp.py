import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_tnp_guard as t
    from freecad_buddy.usecases import tnp_guard
    case = t.SupportFollowTest("test_Should_pass_the_moving_fillet_edge_and_still_break_renumbered_ones_When_pad_grows"); case.setUp()
    fillet = case._add_fillet()
    snapshot = tnp_guard.snapshot_references(case.document)
    say("before grow: fillet edges mapped", [e["mapped"] for r in snapshot if r["owner"] == "Fillet" for e in r["entries"]])
    case._grow_pad()
    audit = case._audit(snapshot)
    say("after grow: valid", fillet.isValid(), fillet.State, "status", audit["status"], "Base", fillet.Base[1])
    for f in case._findings(audit, "Fillet", "Base"): say("  finding", f["verdict"], f["layer"], f["detail"][:140])
    live = [r for r in tnp_guard.snapshot_references(case.document) if r["owner"] == "Fillet"]
    say("live mapped", [e["mapped"] for r in live for e in r["entries"]], [e["indexed"] for r in live for e in r["entries"]])
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
