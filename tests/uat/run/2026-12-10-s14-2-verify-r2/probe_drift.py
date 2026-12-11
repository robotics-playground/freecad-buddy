"""Box + 2-element App::Link array: Base brep hash on pass 1, pass 2 and a fresh pass. Arg: tree root."""

import os
import sys

root = [a for a in sys.argv[1:] if a.startswith("/tmp/fcb-verify-142b/")][-1]
sys.path.insert(0, root + "/src")
import FreeCAD as App  # noqa: E402

from freecad_buddy.usecases.fingerprint import fingerprint  # noqa: E402

doc = App.newDocument("drift")
box = doc.addObject("Part::Box", "Base")
array = doc.addObject("App::Link", "BaseArray")
array.setLink(box)
array.ElementCount = 2
doc.recompute()


def base_hash(**options):
    return {e["name"]: e["brep_sha256"][:8] for e in fingerprint(doc, **options)["objects"]}["Base"]


print("DRIFT", root, "pass1", base_hash(), "pass2", base_hash(), "fresh", base_hash(fresh=True))
sys.stdout.flush()
os._exit(0)
