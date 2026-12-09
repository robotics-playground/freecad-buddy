import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import FreeCAD as App, Part
out = open("/tmp/fcb-infc-b3/probe_purge.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_verify_tools as t
    c = t.VerifySketchTest("test_should_keep_the_touched_flag_when_a_solve_moves_the_geometry"); c.setUp()
    c._fully_constrained_sketch(); sk = c.document.getObject("Sketch"); c.document.recompute()
    from freecad_buddy.usecases import verify
    class P:
        def __getattr__(self, n): return getattr(sk, n)
        def solve(self):
            sk.addGeometry(Part.LineSegment(App.Vector(50, 50, 0), App.Vector(60, 50, 0)), False); return 0
    say("sig before", verify._geometry_signature(P())  is not None, "state", sk.State)
    verify.read_sketch(t._FakeSketchDocument(P()), "Sketch")
    say("after read_sketch", sk.State)
    say("sig after", verify._geometry_signature(sk) == verify._geometry_signature(sk))
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
