"""Second fingerprint pass on the reference copy: which entries are rebuilt. Env FCB_SRC, FCB_DRAWER_COPY, FCB_TIMING_OUT."""

import json
import os
import sys

sys.path.insert(0, os.environ["FCB_SRC"])
import FreeCAD  # noqa: E402

from freecad_buddy.usecases import fingerprint as F  # noqa: E402

doc = FreeCAD.openDocument(os.environ["FCB_DRAWER_COPY"])
doc.recompute()
rebuilt = []
real = F._entry


def spy(name, shape, cached):
    entry = real(name, shape, cached)
    if cached is None or entry is not cached[1]:
        rebuilt.append(name)
    return entry


F._entry = spy
F.fingerprint(doc)
rebuilt.clear()
second = F.fingerprint(doc)
rebuilt = list(rebuilt)
F._entry = real
fresh = F.fingerprint(doc, fresh=True)
links = [o.Name for o in doc.Objects if F._is_link(o)]
other = [(o.Name, o.TypeId) for o in doc.Objects if o.hasExtension("App::LinkBaseExtension") and not F._is_link(o)]
out = {
    "objects": len(doc.Objects),
    "keyed_links": links,
    "link_ext_not_keyed": other,
    "rebuilt_second_pass": rebuilt,
    "links_rebuilt": [n for n in rebuilt if n in links],
    "link_entries_equal_fresh": all(
        a == b
        for a, b in zip(second["objects"], fresh["objects"])
        if a["name"] in links
    ),
}
json.dump(out, open(os.environ["FCB_TIMING_OUT"], "w"), indent=2)
print(json.dumps(out))
os._exit(0)
