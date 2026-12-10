import os, sys, hashlib
sys.path.insert(0, "/tmp/fcb-verify-142/head/src")
import FreeCAD as App
from freecad_buddy.usecases import fingerprint as F
doc = App.newDocument("P")
box = doc.addObject("Part::Box", "Box")
link = doc.addObject("App::Link", "Link"); link.setLink(box); link.ElementCount = 2; doc.recompute()
def parent_dump():
    return {n: hashlib.sha256(F._property_content(link, n)).hexdigest()[:8] for n in link.PropertiesList if "Output" not in link.getPropertyStatus(n)}
def trial(label, change):
    before = parent_dump(); s0 = link.Shape.BoundBox
    change(); doc.recompute()
    after = parent_dump(); s1 = link.Shape.BoundBox
    diff = [n for n in before if before[n] != after.get(n)]
    print(label, "parent props changed:", diff, "shape moved:", str(s0) != str(s1), flush=True)
e = link.ElementList[0]
print("element props:", [n for n in e.PropertiesList if "Output" not in e.getPropertyStatus(n)], flush=True)
trial("elem Placement", lambda: setattr(e, "Placement", App.Placement(App.Vector(0,7,0), App.Rotation())))
trial("elem Scale", lambda: setattr(e, "Scale", 3.0))
trial("elem ScaleVector", lambda: setattr(e, "ScaleVector", App.Vector(1,2,1)))
os._exit(0)
