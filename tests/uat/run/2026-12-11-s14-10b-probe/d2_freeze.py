"""D2 fix probe, option B: add the shape to a throwaway compound before it is serialized.

Prints pass1 / pass2 / fresh hashes of the box with the plain serializer and with the frozen one,
the cost of the throwaway compound, and what Shell.add does on a frozen shell.
"""

import hashlib
import os
import sys
import time

sys.path.insert(0, "/repo/src")
import FreeCAD as App  # noqa: E402
import Part  # noqa: E402

from freecad_buddy.usecases import fingerprint as fp  # noqa: E402


def frozen(shape):
    Part.Compound([shape])
    return hashlib.sha256(fp._serialize(shape)).hexdigest()[:8]


doc = App.newDocument("drift")
box = doc.addObject("Part::Box", "Base")
doc.recompute()
first = frozen(box.Shape)
array = doc.addObject("App::Link", "BaseArray")
array.setLink(box)
array.ElementCount = 2
doc.recompute()
array.Shape
print("frozen before link", first, "after link read", frozen(box.Shape))

shape = box.Shape
started = time.perf_counter()
for _ in range(1000):
    Part.Compound([shape])
print("throwaway compound per call", round((time.perf_counter() - started) * 1000, 4), "us")

shell = Part.makeBox(1, 1, 1).Shells[0]
Part.Compound([shell])
face = Part.makeBox(2, 2, 2).Faces[0]
try:
    shell.add(face)
    print("Shell.add on frozen shell: no error, faces", len(shell.Faces))
except Exception as exc:  # noqa: BLE001
    print("Shell.add on frozen shell:", type(exc).__name__, exc)
sys.stdout.flush()
os._exit(0)
