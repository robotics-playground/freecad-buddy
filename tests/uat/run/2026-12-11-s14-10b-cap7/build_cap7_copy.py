"""Build the CAP-7 run-time copy (decision 52): the reference copy without seat_plug and its dependents.

Run in fcb-desktop under freecadcmd: build_cap7_copy.py <source copy> <output path>.
Never run on the original reference document; never commit the output.
"""

import os
import sys

import FreeCAD as App

FUSE = "sherpa_core_with_deck"
args = [a for a in sys.argv[1:] if not a.endswith(".py")]
source, output = args[-2], args[-1]
doc = App.openDocument(source)
seat = doc.getObject("seat_plug")
doomed = {seat.Name} | {obj.Name for obj in seat.InListRecursive}
print("delete", len(doomed), sorted(doomed))
if FUSE in doomed:
    print("ABORT: the fuse depends on seat_plug")
    sys.stdout.flush()
    os._exit(2)
while doomed:
    leaves = [name for name in doomed if not any(o.Name in doomed for o in doc.getObject(name).InList)]
    for name in leaves:
        doc.removeObject(name)
        doomed.discard(name)
touched = [o.Name for o in doc.Objects if "Touched" in o.State or "Invalid" in o.State]
print("after delete, no recompute, touched or invalid:", touched)
doc.saveAs(output)
print("saved", output, "objects", len(doc.Objects))
sys.stdout.flush()
os._exit(0 if not touched else 3)
