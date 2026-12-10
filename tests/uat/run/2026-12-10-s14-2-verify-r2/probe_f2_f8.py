"""Probe two surviving mutants. Arg: tree root. Prints Output properties of App::Link and
App::LinkElement (f2) and cached-vs-fresh after an array element moves on a warm cache (f8)."""

import os
import sys

root = [a for a in sys.argv[1:] if a.startswith("/tmp/fcb-verify-142b/")][-1]
sys.path.insert(0, root + "/src")
import FreeCAD as App  # noqa: E402

from freecad_buddy.usecases import fingerprint as fp  # noqa: E402

doc = App.newDocument("probe")
box = doc.addObject("Part::Box", "Box")
link = doc.addObject("App::Link", "Link")
link.LinkedObject = box
link.ElementCount = 2
doc.recompute()
for obj in (link, link.ElementList[0]):
    out = [n for n in obj.PropertiesList if "Output" in obj.getPropertyStatus(n)]
    print("OUTPUT", obj.TypeId, out)

fp.fingerprint(doc)
fp.fingerprint(doc)
link.ElementList[0].Placement = App.Placement(App.Vector(0, 7, 0), App.Rotation())
doc.recompute()
cached = {e["name"]: e for e in fp.fingerprint(doc)["objects"]}
fresh = {e["name"]: e for e in fp.fingerprint(doc, fresh=True)["objects"]}
print("F8 Link cached com", cached["Link"]["massprops"]["com"], "fresh com", fresh["Link"]["massprops"]["com"])
print("F8", "STALE" if cached["Link"] != fresh["Link"] else "equal")
sys.stdout.flush()
os._exit(0)
