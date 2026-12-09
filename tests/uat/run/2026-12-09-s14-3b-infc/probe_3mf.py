import os, sys, zipfile
sys.path.insert(0, "/repo/src")
import FreeCAD as App, Part, MeshPart
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from freecad_buddy.usecases import shim
    meshes = [MeshPart.meshFromShape(Shape=Part.makeBox(i + 1, 2, 3), LinearDeflection=0.1, AngularDeflection=0.5, Relative=False) for i in range(3)]
    shim.export_meshes(meshes, "/tmp/pt/m.3mf")
    z = zipfile.ZipFile("/tmp/pt/m.3mf")
    say("parts", z.namelist())
    data = z.read("3D/3dmodel.model").decode()
    say("model head", data[:700].replace("\n", " "))
    import re
    say("object tags", re.findall(r"<object[^>]*>", data)[:5])
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
