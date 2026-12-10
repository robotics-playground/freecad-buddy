import os, sys
root = sys.argv[-1]
sys.path.insert(0, root + "/src")
import FreeCAD as App
from freecad_buddy.usecases import fingerprint as F
for with_link in (False, True):
    doc = App.newDocument("Q%d" % with_link)
    box = doc.addObject("Part::Box", "Box")
    if with_link:
        l = doc.addObject("App::Link", "Link"); l.setLink(box); l.ElementCount = 2
    doc.recompute()
    h = lambda r: {x["name"]: x["brep_sha256"][:8] for x in r["objects"]}
    a = F.fingerprint(doc, fresh=True); b = F.fingerprint(doc, fresh=True); c = F.fingerprint(doc, fresh=True)
    print("link=%s" % with_link, "pass1", h(a), "pass2", h(b), "pass3", h(c), flush=True)
os._exit(0)
