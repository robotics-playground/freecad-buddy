"""CAP-7 copy, built in the container GUI FreeCAD through script_exec (recompute: false).

Deletes seat_plug and its InListRecursive from the open private copy, then saves it under
/tmp/fcb-1410b/cap7/cap7.FCStd. Run as: exec(open(<this file>).read()) with `doc` bound.
"""

FUSE = "sherpa_core_with_deck"
OUTPUT = "/tmp/fcb-1410b/cap7/cap7.FCStd"
seat = doc.getObject("seat_plug")  # noqa: F821 - bound by script_exec
doomed = {seat.Name} | {obj.Name for obj in seat.InListRecursive}
assert FUSE not in doomed, "the fuse depends on seat_plug"
touched_before = sorted(o.Name for o in doc.Objects if "Touched" in o.State)  # noqa: F821
deleted = sorted(doomed)
while doomed:
    leaves = [n for n in doomed if not any(o.Name in doomed for o in doc.getObject(n).InList)]  # noqa: F821
    for name in leaves:
        doc.removeObject(name)  # noqa: F821
        doomed.discard(name)
touched_by_delete = sorted(o.Name for o in doc.Objects if "Touched" in o.State)  # noqa: F821
# The deletion marks datum planes and sketches of the same Body as touched. Recomputing them on
# 26.3 makes square_top "multiple solids" (settle.log), which is not the CAP-7 subject, so their
# stored shapes are kept and the flags are cleared.
for name in touched_by_delete:
    doc.getObject(name).purgeTouched()  # noqa: F821
touched_after = sorted(o.Name for o in doc.Objects if "Touched" in o.State or "Invalid" in o.State)  # noqa: F821
doc.saveAs(OUTPUT)  # noqa: F821
result = {"deleted": deleted, "touched_before": touched_before, "purged": touched_by_delete,
          "touched_after": touched_after,
          "objects": len(doc.Objects)}  # noqa: F821
