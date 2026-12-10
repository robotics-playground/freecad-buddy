import os, sys
root = sys.argv[-1]
sys.path.insert(0, root + "/src"); sys.path.insert(0, root + "/tests")
import FreeCAD as App
from freecad_buddy.usecases import fingerprint as F
from infc.test_fingerprint_link_cache import _rebuilt, _moved
F._ENTRY_CACHE.clear()
doc = App.newDocument("link_cache")
box = doc.addObject("Part::Box", "Box")
link = doc.addObject("App::Link", "Link"); link.LinkedObject = box; doc.recompute()
link.ElementCount = 2; doc.recompute()
before = F.fingerprint(doc)
link.ElementList[0].Placement = _moved(y=7.0); doc.recompute()
after, rebuilt = _rebuilt(doc)
fresh = F.fingerprint(doc, fresh=True)
g = lambda r: {x["name"]: x["massprops"]["com"] for x in r["objects"]}
print("rebuilt:", rebuilt, flush=True)
print("after:", g(after), after["digest"][:8], flush=True)
print("fresh:", g(fresh), fresh["digest"][:8], flush=True)
os._exit(0)
