"""D2 fix probe: does a topology copy hide the TShape flags, and what does it cost?

Mode `flags`: a box, its serialization hash plain and through copy(copyGeom=False), before and
after a link array reads it and after a tessellation.
Mode `cost <path>`: on a private copy of the reference document, per object time of the plain
serialization, the copy + serialization, and the mass properties; totals printed.
Run in fcb-desktop under freecadcmd with /repo/src on sys.path.
"""

import hashlib
import os
import sys
import time

sys.path.insert(0, "/repo/src")
import FreeCAD as App  # noqa: E402

from freecad_buddy.usecases import fingerprint as fp  # noqa: E402


def plain(shape):
    return hashlib.sha256(fp._serialize(shape)).hexdigest()[:8]


def copied(shape):
    return hashlib.sha256(
        fp._serialize(shape.copy(copyGeom=False, noElementMap=True))
    ).hexdigest()[:8]


args = [a for a in sys.argv[1:] if not a.endswith(".py")]
mode = args[-2] if len(args) >= 2 and args[-2] == "cost" else args[-1]

if mode == "flags":
    doc = App.newDocument("drift")
    box = doc.addObject("Part::Box", "Base")
    doc.recompute()
    held = box.Shape
    print("start            plain", plain(held), "copy", copied(held))
    array = doc.addObject("App::Link", "BaseArray")
    array.setLink(box)
    array.ElementCount = 2
    doc.recompute()
    array.Shape
    print("after link read  plain", plain(held), "copy", copied(held))
    held.tessellate(0.1)
    print("after tessellate plain", plain(held), "copy", copied(held))
elif mode == "cost":
    doc = App.openDocument(args[-1])
    totals = {"serialize": 0.0, "copy_serialize": 0.0, "massprops": 0.0}
    rows = []
    for obj in sorted(doc.Objects, key=lambda o: o.Name):
        if fp._is_datum(obj) or fp._is_link(obj):
            continue
        shape = getattr(obj, "Shape", None)
        if shape is None or shape.isNull():
            continue
        t0 = time.perf_counter()
        fp._serialize(shape)
        t1 = time.perf_counter()
        fp._serialize(shape.copy(copyGeom=False, noElementMap=True))
        t2 = time.perf_counter()
        fp._massprops(shape)
        t3 = time.perf_counter()
        totals["serialize"] += t1 - t0
        totals["copy_serialize"] += t2 - t1
        totals["massprops"] += t3 - t2
        rows.append((t2 - t1, obj.Name, t1 - t0, len(shape.Faces)))
    for row in sorted(rows, reverse=True)[:8]:
        print(f"  {row[1]:<28} faces {row[3]:>5} serialize {row[2]:.3f} s copy+serialize {row[0]:.3f} s")
    print("objects", len(rows), {k: round(v, 3) for k, v in totals.items()})
    t0 = time.perf_counter()
    fp.fingerprint(doc, fresh=True)
    print("fresh fingerprint", round(time.perf_counter() - t0, 3), "s")

sys.stdout.flush()
os._exit(0)
