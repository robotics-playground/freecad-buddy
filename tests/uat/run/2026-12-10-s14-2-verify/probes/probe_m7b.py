import os, sys
root = sys.argv[-1]
sys.path.insert(0, root + "/src")
import FreeCAD as App
from freecad_buddy.usecases import fingerprint as F
doc = App.newDocument("P")
box = doc.addObject("Part::Box", "Box")
link = doc.addObject("App::Link", "Link"); link.setLink(box); link.ElementCount = 2; doc.recompute()
def rec(**kw):
    r = F.fingerprint(doc, **kw); return {x["name"]: (x["brep_sha256"][:8], x["massprops"]["com"]) for x in r["objects"]}, r["digest"][:8]
print("A cached", rec(), flush=True)
print("B fresh ", rec(fresh=True), flush=True)
print("C fresh ", rec(fresh=True), flush=True)
print("D cached", rec(), flush=True)
link.ElementList[0].Placement = App.Placement(App.Vector(0,7,0), App.Rotation()); doc.recompute()
print("-- moved i0", flush=True)
print("E cached", rec(), flush=True)
print("F fresh ", rec(fresh=True), flush=True)
print("G cached", rec(), flush=True)
os._exit(0)
