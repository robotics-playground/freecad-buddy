import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_document_undo as t
    from freecad_buddy.usecases import fingerprint as fpm
    c = t.ExpectFingerprintRecordTest("test_a_record_expectation_matches_on_geometry_when_the_bytes_differ"); c.setUp()
    pre = c._pad_a_sketch()
    say("pre entries", [(e["name"], e["brep_sha256"][:8]) for e in pre["objects"]], pre["digest"][:8])
    with t._profile_serialized_differently():
        cur = fpm.fingerprint(c.document)
        say("patched with pad", [(e["name"], e["brep_sha256"][:8]) for e in cur["objects"]], cur["digest"][:8])
        s = c.registry.document_undo(doc=c.handle, expect_fingerprint=pre)["structured_content"]
        say("after undo", s["fingerprint_before"][:8], s["fingerprint_after"][:8], s["matches_pre_op"])
        aft = fpm.fingerprint(c.document); say("after entries", [(e["name"], e["brep_sha256"][:8]) for e in aft["objects"]])
        say("shape types", [(o.Name, o.Shape.ShapeType, len(o.Shape.Solids)) for o in c.document.Objects if hasattr(o, "Shape")])
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
