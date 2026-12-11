"""D2 cause probe: what changes in a box's serialization when a link array uses it.

Run in fcb-desktop under freecadcmd. Prints the BRep text lines that differ (flags, triangulation)
and the exportBinary hash at each step.
"""

import difflib
import hashlib
import io
import os
import sys
import tempfile

import FreeCAD as App


def brep_text(shape):
    buffer = io.BytesIO()
    shape.exportBrep(buffer)
    return buffer.getvalue().decode("ascii", "replace").splitlines()


def binary_hash(shape):
    fd, path = tempfile.mkstemp(suffix=".bin")
    os.close(fd)
    try:
        shape.exportBinary(path)
        with open(path, "rb") as handle:
            return hashlib.sha256(handle.read()).hexdigest()[:8]
    finally:
        os.remove(path)


def show(label, before, after):
    diff = [
        line
        for line in difflib.unified_diff(before, after, lineterm="", n=0)
        if not line.startswith(("---", "+++"))
    ]
    print(f"== {label}: {len(diff)} diff lines")
    for line in diff[:40]:
        print("  ", line)


mode = sys.argv[-1]
doc = App.newDocument("drift")
box = doc.addObject("Part::Box", "Base")
doc.recompute()
shape0 = box.Shape
t0, b0 = brep_text(shape0), binary_hash(shape0)
print("isNull", shape0.isNull(), "bin0", b0)

if mode == "link":
    array = doc.addObject("App::Link", "BaseArray")
    array.setLink(box)
    array.ElementCount = 2
    doc.recompute()
    t1, b1 = brep_text(shape0), binary_hash(shape0)
    print("after link recompute: same TShape", shape0.isEqual(box.Shape), "bin1", b1)
    show("held shape after link recompute", t0, t1)
    link_shape = array.Shape
    t2, b2 = brep_text(shape0), binary_hash(shape0)
    print("after array.Shape read: bin2", b2, "link solids", len(link_shape.Solids))
    show("held shape after array.Shape read", t1, t2)
    t3 = brep_text(box.Shape)
    show("fresh box.Shape vs held after read", t2, t3)
elif mode == "check":
    valid = shape0.isValid()
    t1, b1 = brep_text(shape0), binary_hash(shape0)
    print("after isValid", valid, "bin1", b1)
    show("held shape after isValid", t0, t1)
    shape0.tessellate(0.1)
    t2, b2 = brep_text(shape0), binary_hash(shape0)
    print("after tessellate bin2", b2)
    show("held shape after tessellate", t1, t2)
elif mode == "compound":
    import Part

    compound = Part.makeCompound([shape0, shape0.copy()])
    t1, b1 = brep_text(shape0), binary_hash(shape0)
    print("after makeCompound bin1", b1, len(compound.Solids))
    show("held shape after makeCompound", t0, t1)

sys.stdout.flush()
os._exit(0)
