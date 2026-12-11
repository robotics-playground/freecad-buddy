"""Cost of the throwaway Part.Compound in _serialize on the reference copy (headless).

Times Part.Compound([shape]) per object, then a fresh fingerprint through the working-tree code,
twice. Arg: path of a private copy.
"""

import os
import sys
import time

sys.path.insert(0, "/repo/src")
import FreeCAD as App  # noqa: E402
import Part  # noqa: E402

from freecad_buddy.usecases import fingerprint as fp  # noqa: E402

doc = App.openDocument([a for a in sys.argv[1:] if a.endswith(".FCStd")][-1])
rows = []
total = 0.0
for obj in sorted(doc.Objects, key=lambda o: o.Name):
    if fp._is_datum(obj):
        continue
    shape = getattr(obj, "Shape", None)
    if shape is None or shape.isNull():
        continue
    started = time.perf_counter()
    Part.Compound([shape])
    spent = time.perf_counter() - started
    total += spent
    rows.append((spent, obj.Name, len(shape.Faces)))
for spent, name, faces in sorted(rows, reverse=True)[:6]:
    print(f"  {name:<28} faces {faces:>6} compound {spent * 1000:.2f} ms")
print(f"objects {len(rows)} compound total {total * 1000:.1f} ms")
for attempt in (1, 2):
    started = time.perf_counter()
    fp.fingerprint(doc, fresh=True)
    print(f"fresh fingerprint {attempt}: {time.perf_counter() - started:.3f} s")
sys.stdout.flush()
os._exit(0)
