"""S14-2-ARRAY scenario headless: cached vs fresh per entry after the axis turns. Arg: tree root."""

import os
import sys

root = [a for a in sys.argv[1:] if a.startswith("/tmp/fcb-verify-142b/")][-1]
sys.path.insert(0, root + "/src")
import FreeCAD as App  # noqa: E402

from freecad_buddy.usecases.fingerprint import fingerprint  # noqa: E402

doc = App.newDocument("polar")
box = doc.addObject("Part::Box", "Base")
box.Placement = App.Placement(App.Vector(20, 0, 0), App.Rotation())
axis = doc.addObject("App::Line", "Axis")
array = doc.addObject("Part::LinkArrayPolar", "Array")
array.LinkedObject = box
array.Axis = axis
array.ShowElement = False
doc.recompute()
fingerprint(doc)
axis.Placement = App.Placement(App.Vector(0, 0, 0), App.Rotation(App.Vector(0, 1, 0), 90))
doc.recompute()


def entries(**options):
    return {e["name"]: e["brep_sha256"][:8] for e in fingerprint(doc, **options)["objects"]}


print("POLAR", root, "cached", entries(), "fresh", entries(fresh=True))
sys.stdout.flush()
os._exit(0)
