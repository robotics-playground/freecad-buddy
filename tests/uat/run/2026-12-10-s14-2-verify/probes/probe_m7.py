import os, sys
root = sys.argv[-1]
sys.path.insert(0, root + "/src")
import FreeCAD as App
from freecad_buddy.usecases import fingerprint as F
doc = App.newDocument("P")
box = doc.addObject("Part::Box", "Box")
link = doc.addObject("App::Link", "Link"); link.setLink(box); link.ElementCount = 2; doc.recompute()
print("objects:", [(o.Name, o.TypeId, F._is_link(o)) for o in doc.Objects], flush=True)
F.fingerprint(doc)
print("key Link:", F._link_key(link, doc, {"Box": {"brep_sha256": "x"}}), flush=True)
print("cached keys:", {n: isinstance(v[0], str) for n, v in F._ENTRY_CACHE["P"].items()}, flush=True)
e = link.ElementList[0]
print("elem LinkedObject:", e.LinkedObject, flush=True)
e.Placement = App.Placement(App.Vector(0,7,0), App.Rotation()); doc.recompute()
c = {x["name"]: x["brep_sha256"] for x in F.fingerprint(doc)["objects"]}
f = {x["name"]: x["brep_sha256"] for x in F.fingerprint(doc, fresh=True)["objects"]}
print("stale entries:", [n for n in f if c.get(n) != f[n]], flush=True)
os._exit(0)
