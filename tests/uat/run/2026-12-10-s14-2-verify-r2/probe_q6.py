"""Link-free document (box, cylinder, cut, sphere): digest under one tree. Arg: tree root."""

import os
import sys

root = [a for a in sys.argv[1:] if a.startswith("/tmp/fcb-verify-142b/")][-1]
sys.path.insert(0, root + "/src")
import FreeCAD as App  # noqa: E402

from freecad_buddy.usecases.fingerprint import fingerprint  # noqa: E402

doc = App.newDocument("q6")
box = doc.addObject("Part::Box", "Box")
cylinder = doc.addObject("Part::Cylinder", "Cylinder")
cut = doc.addObject("Part::Cut", "Cut")
cut.Base, cut.Tool = box, cylinder
sphere = doc.addObject("Part::Sphere", "Sphere")
sphere.Placement = App.Placement(App.Vector(40, 0, 0), App.Rotation())
doc.recompute()
print("Q6", root, fingerprint(doc, fresh=True)["digest"], fingerprint(doc)["digest"])
sys.stdout.flush()
os._exit(0)
