import sys; sys.path.insert(0, "/repo/src")
import FreeCAD as App, tempfile, os
from freecad_buddy.usecases import fingerprint as F
t = tempfile.mkdtemp()
d = App.newDocument("P"); b = d.addObject("Part::Box","Box")
d2 = App.newDocument("Q"); b2 = d2.addObject("Part::Box","Box2")
d.recompute(); d2.recompute()
d.saveAs(os.path.join(t,"p.FCStd")); d2.saveAs(os.path.join(t,"q.FCStd"))
calls=[]; orig=F._serialize
def ser(s): calls.append(1); return orig(s)
F._serialize=ser
def fp(**k):
    calls.clear(); r=F.fingerprint(d,**k); return r["digest"][:8], len(calls)
x = d.addObject("App::Link","X"); x.LinkedObject=b2; d.recompute()
print("xdoc", x.LinkedObject.Document.Name, fp(), fp())
b2.Length = 50; d2.recompute(); d.recompute(); print("xdoc target changed", fp(), x.Shape.BoundBox.XLength)
y = d.addObject("App::Link","Y")
y.setLink(b, "Face1"); d.recompute(); print("sub", y.LinkedObject, fp(), fp(), fp(link_cache=False))
y.setLink(b, "Face2"); d.recompute(); print("sub2", fp(), fp())
