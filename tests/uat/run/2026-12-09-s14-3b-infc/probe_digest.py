import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_confirm_gate as t
    from freecad_buddy.usecases import features, preview
    from freecad_buddy.usecases.fingerprint import fingerprint
    from freecad_buddy.hosts.tool_catalog import preview_op_table
    c = t.SpentTokenTest("test_a_token_accepted_once_is_refused_the_second_time"); c.setUp()
    pad = c.pad({"preview_id": c.preview_pad()["preview_id"]}); say("pad", pad["status"])
    doc = c.document
    d0 = fingerprint(doc)["digest"]; d0f = fingerprint(doc, fresh=True)["digest"]
    say("d0 cached", d0[:10], "fresh", d0f[:10])
    doc.recompute(); say("after plain recompute", fingerprint(doc, fresh=True)["digest"][:10], "touched", [o.Name for o in doc.Objects if "Touched" in o.State])
    pad_obj = doc.getObject("Pad"); pad_obj.Length = 5.0; say("state after same write", pad_obj.State)
    doc.recompute(); say("after same-value write + recompute fresh", fingerprint(doc, fresh=True)["digest"][:10])
    pad_obj.touch(); doc.recompute(); say("after touch + recompute fresh", fingerprint(doc, fresh=True)["digest"][:10])
    for e in fingerprint(doc, fresh=True)["objects"]: say("  entry", e["name"], e["brep_sha256"][:10])
    pad_obj.touch(); doc.recompute()
    for e in fingerprint(doc, fresh=True)["objects"]: say("  entry2", e["name"], e["brep_sha256"][:10])
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
