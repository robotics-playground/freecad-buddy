import sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
import unittest
from infc import test_unverified_close as t
from freecad_buddy.usecases import fingerprint as fp, confirm
import FreeCAD as App, Part

class P(t.PreviewTest):
    def runTest(self):
        self.defer_a_pad()
        d0 = fp.fingerprint(self.document())["digest"]
        token = self.preview()["structured_content"]["preview_id"]
        print("D0", d0[:10], "payload fp", confirm.decode_preview_token(token)["fingerprint_before"][:10])
        self.document().getObject("Sk").addGeometry(Part.LineSegment(App.Vector(20, 20, 0), App.Vector(30, 20, 0)), True)
        self.document().recompute()
        d1 = fp.fingerprint(self.document())["digest"]
        print("D1", d1[:10], "members", self.members(), "auto", confirm.auto_approve())
        try:
            e = self.apply(token)
            print("APPLY", e["status"], e.get("detail"))
        except Exception as exc:
            print("RAISED", type(exc).__name__, exc)
r = unittest.TextTestRunner(stream=sys.stderr).run(P())
