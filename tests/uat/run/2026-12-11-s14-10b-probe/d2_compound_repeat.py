"""Is the Part.Compound cost paid once per shape (FreeCAD sub-shape cache) or on every call?"""
import os, sys, time
sys.path.insert(0, "/repo/src")
import FreeCAD as App  # noqa: E402
import Part  # noqa: E402
from freecad_buddy.usecases import fingerprint as fp  # noqa: E402
doc = App.openDocument([a for a in sys.argv[1:] if a.endswith(".FCStd")][-1])
for name in ("print_core_with_deck", "sherpa_core_with_deck", "print_sensor_option1"):
    obj = doc.getObject(name)
    times = []
    shape = obj.Shape
    for label, target in (("first", shape), ("same object", shape), ("new obj.Shape", obj.Shape)):
        t = time.perf_counter(); Part.Compound([target]); times.append(f"{label} {1000*(time.perf_counter()-t):.1f} ms")
    t = time.perf_counter(); fp._serialize(obj.Shape); ser = 1000 * (time.perf_counter() - t)
    t = time.perf_counter(); fp._massprops(obj.Shape); mp = 1000 * (time.perf_counter() - t)
    print(name, "|", "; ".join(times), f"| _serialize {ser:.1f} ms | _massprops {mp:.1f} ms")
sys.stdout.flush(); os._exit(0)
