import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_g2_driver as t
    from freecad_buddy.usecases import fingerprint as fpm
    case = t.DrivenCaseTest("test_should_match_the_pre_op_state_on_geometry_when_undoing_a_padded_sketch"); case.setUp()
    real_entry = fpm._entry
    def spy(name, shape, cached):
        e = real_entry(name, shape, cached)
        say("  entry", name, "cached_hit", cached is not None and cached[0].isEqual(shape), e["brep_sha256"][:10]); return e
    fpm._entry = spy
    outcome = t.case_run.run_case(case.case, case.resolver)
    say("before", outcome.mutation["fingerprint_before"]["digest"][:10], "undo before", outcome.undo["fingerprint_before"][:10], "undo after", outcome.undo["fingerprint_after"][:10], "matches", outcome.undo["matches_pre_op"])
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
