import os
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
d = App.newDocument("c")
a = d.addObject("Part::Box", "A"); b = d.addObject("Part::Box", "B"); b.Placement.Base = App.Vector(5, 0, 0)
d.recompute()
for kind in ("Part::Cut", "Part::Common", "Part::Fuse"):
    r = d.addObject(kind, "R" + kind[-3:])
    if kind == "Part::Cut": r.Base = a; r.Tool = b
    else: r.Base = a; r.Tool = b
    d.recompute()
    s = r.Shape
    say(kind, "null", s.isNull(), "type", s.ShapeType, "valid", s.isValid(), "vol", getattr(s, "Volume", None), "solids", len(s.Solids), "state", r.State)
out.close(); os._exit(0)
