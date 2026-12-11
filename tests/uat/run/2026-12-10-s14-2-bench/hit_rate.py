"""Second fingerprint pass on the reference copy: which entries are rebuilt (cache misses)."""
import json, os, sys
sys.path.insert(0, "/repo/src")
import FreeCAD
from freecad_buddy.usecases import fingerprint as F
doc = FreeCAD.openDocument(os.environ["FCB_DRAWER_COPY"]); doc.recompute()
rebuilt = []; real = F._entry
def spy(name, shape, cached):
    e = real(name, shape, cached)
    if cached is None or e is not cached[1]: rebuilt.append(name)
    return e
F._entry = spy
F.fingerprint(doc); rebuilt.clear(); F.fingerprint(doc)
links = [o.Name for o in doc.Objects if F._is_link(o)]
other_link_ext = [(o.Name, o.TypeId) for o in doc.Objects if o.hasExtension("App::LinkBaseExtension") and not F._is_link(o)]
out = {"objects": len(doc.Objects), "keyed_links": links, "link_ext_not_keyed": other_link_ext, "rebuilt_second_pass": rebuilt}
json.dump(out, open(os.environ["FCB_TIMING_OUT"], "w"), indent=2); print(json.dumps(out))
os._exit(0)
