"""Part.Compound cost when the wrapper's element map is cleared first; the document shape keeps its map."""
import os, sys, time
sys.path.insert(0, "/repo/src")
import FreeCAD as App  # noqa: E402
import Part  # noqa: E402
from freecad_buddy.usecases import fingerprint as fp  # noqa: E402
doc = App.openDocument([a for a in sys.argv[1:] if a.endswith(".FCStd")][-1])
for name in ("print_core_with_deck", "sherpa_core_with_deck", "print_sensor_option1"):
    obj = doc.getObject(name)
    before = obj.Shape.ElementMapSize
    wrapper = obj.Shape
    t = time.perf_counter(); wrapper.ElementMap = {}; Part.Compound([wrapper]); spent = 1000 * (time.perf_counter() - t)
    t = time.perf_counter(); wrapper2 = Part.Shape(obj.Shape); spent2 = 1000 * (time.perf_counter() - t)
    print(name, f"cleared+compound {spent:.1f} ms; map size doc before {before} after {obj.Shape.ElementMapSize}; wrapper {wrapper.ElementMapSize}")
# Free flag check on a box: does the cleared-map wrapper still freeze the TShape?
d2 = App.newDocument("box")
box = d2.addObject("Part::Box", "Base"); d2.recompute()
h0 = fp.hashlib.sha256(fp._serialize.__wrapped__(box.Shape) if hasattr(fp._serialize, "__wrapped__") else b"").hexdigest()[:8]
w = box.Shape; w.ElementMap = {}; Part.Compound([w])
link = d2.addObject("App::Link", "L"); link.setLink(box); link.ElementCount = 2; d2.recompute(); link.Shape
print("box frozen via cleared wrapper:", fp.hashlib.sha256(fp._serialize(box.Shape)).hexdigest()[:8])
sys.stdout.flush(); os._exit(0)
