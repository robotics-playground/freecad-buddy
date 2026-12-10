import sys; sys.path.insert(0, "/repo/src")
import FreeCAD as App
from unittest import mock
from freecad_buddy.usecases import fingerprint as F
import sys
d = App.newDocument("P")
b = d.addObject("Part::Box","Box")
l = d.addObject("App::Link","Lnk"); l.LinkedObject = b
l2 = d.addObject("App::Link","Chain"); l2.LinkedObject = l
d.recompute()
calls=[]
orig=F._serialize
def ser(s): calls.append(1); return orig(s)
F._serialize=ser
def fp(**k):
    calls.clear(); r=F.fingerprint(d,**k); return r["digest"], len(calls)
print(F.__file__); print("first", fp()); print("second", fp()); print("fresh", fp(fresh=True)); print("nolink", fp(link_cache=False))
l.Placement = App.Placement(App.Vector(5,0,0),App.Rotation()); d.recompute()
print("moved", fp()); 
l.Placement = App.Placement(); d.recompute(); print("back", fp())
l.ElementCount=2; d.recompute(); print("count", fp()); print([o.Name for o in d.Objects])
l.ElementList[0].Placement = App.Placement(App.Vector(0,7,0),App.Rotation()); d.recompute(); print("elem", fp())
l.ElementCount=0; d.recompute(); print("count0", fp())
l.LinkTransform=True; d.recompute(); print("transform", fp())
l.LinkPlacement = App.Placement(App.Vector(0,0,3),App.Rotation()); d.recompute(); print("linkplacement", fp())
l.Scale = 2.0; d.recompute(); print("scale", fp())
b.Length = 33; d.recompute(); print("target", fp())
d2 = App.newDocument("Q"); b2 = d2.addObject("Part::Box","Box2"); x = d.addObject("App::Link","X"); x.LinkedObject=b2; d.recompute()
print("xdoc", fp(), fp())
y = d.addObject("App::Link","Y")
try:
    y.setLink(b, "Face1") ; print("setLink ok", y.LinkedObject, d.recompute())
except Exception as e: print("setLink err", e)
print("sub", fp(), fp())
try:
    y.setLink(b, "Face2"); d.recompute(); print("sub2", fp())
except Exception as e: print(e)
