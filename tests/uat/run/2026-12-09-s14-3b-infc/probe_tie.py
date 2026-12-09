import os, sys
import FreeCAD as App, Part
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    box = Part.makeBox(20, 20, 10)
    comp = Part.Compound([box, box.copy()])
    say("compound mapped:", [comp.getElementMappedName("Face%d" % i) for i in (1, 2, 7, 8)])
    say("box mapped:", [box.getElementMappedName("Face%d" % i) for i in (1, 2)])
    s = Part.Shape(); s.importBrepFromString(comp.exportBrepToString())
    say("brep round trip mapped:", [s.getElementMappedName("Face%d" % i) for i in (1, 2, 7, 8)], s.ShapeType, len(s.Faces))
    s2 = Part.Compound([box, box.copy()]).copy()
    say("copy mapped:", [s2.getElementMappedName("Face%d" % i) for i in (1, 7)])
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
