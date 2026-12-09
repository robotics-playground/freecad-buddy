import os
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
d = App.newDocument("l"); b = d.addObject("Part::Box", "B"); l = d.addObject("App::Link", "L"); l.LinkedObject = b
l.Placement = App.Placement(App.Vector(30, 0, 0), App.Rotation()); d.recompute()
sh = getattr(l, "Shape", "NOATTR")
out.write(f"has Shape: {sh!r} type {type(sh)}\n")
try:
    out.write(f"bbox {sh.BoundBox}\n")
except Exception as e: out.write(f"bbox err {e!r}\n")
import Part
out.write(f"getShape bbox {Part.getShape(l).BoundBox}\n"); out.close(); os._exit(0)
