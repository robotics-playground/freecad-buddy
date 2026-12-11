import os, sys, time
import FreeCAD as App, Part
import FreeCADGui
log = open("/tmp/pt/result.txt", "w")
def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n"); log.flush()
try:
    FreeCADGui.setupWithoutGUI()
    from PySide import QtGui
    QtGui.QGuiApplication([])
    from pivy import coin
    say("names", sorted(n for n in dir(FreeCADGui) if not n.startswith("_")))
    shape = Part.makeBox(10, 20, 30)
    verts, tris = shape.tessellate(0.1)
    coords = coin.SoCoordinate3(); coords.point.setValues(0, len(verts), [(v.x, v.y, v.z) for v in verts])
    idx = []
    for a, b, c in tris: idx += [a, b, c, -1]
    face = coin.SoIndexedFaceSet(); face.coordIndex.setValues(0, len(idx), idx)
    sep = coin.SoSeparator(); sep.addChild(coords); sep.addChild(face)
    root = coin.SoSeparator(); cam = coin.SoOrthographicCamera(); root.addChild(cam)
    root.addChild(coin.SoDirectionalLight()); root.addChild(sep)
    vp = coin.SbViewportRegion(200, 200); cam.viewAll(root, vp)
    r = FreeCADGui.SoQtOffscreenRenderer(200, 200); r.setBackgroundColor(1, 1, 1)
    t = time.monotonic(); r.render(root); r.writeToImage("/tmp/pt/tess.png"); say("render s", round(time.monotonic() - t, 3))
    img = QtGui.QImage("/tmp/pt/tess.png"); say("size", img.width(), img.height(), "center", hex(img.pixel(100, 100)), "corner", hex(img.pixel(0, 0)))
except BaseException as exc:
    import traceback; say("EXC", repr(exc), traceback.format_exc())
finally:
    log.close(); os._exit(0)
