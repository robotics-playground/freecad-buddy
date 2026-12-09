import os, sys, time, tempfile
sys.path.insert(0, "/repo/src")
import FreeCAD as App, Part
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from freecad_buddy.adapters import render_probe
    from freecad_buddy.contracts.render import SceneSpec
    from freecad_buddy.usecases import screenshot
    d = App.newDocument("c"); b = d.addObject("Part::Box", "Box"); d.recompute()
    cyl = d.addObject("Part::Cylinder", "Cyl"); d.recompute()
    port = render_probe.OffscreenRenderPort()
    t = time.monotonic(); say("capability", render_probe.render_capability(), round(time.monotonic() - t, 3))
    for objs in (["Box"], ["Box", "Cyl"]):
        times = []
        for i in range(4):
            sc = SceneSpec(objects=objs, orientation=screenshot._CAMERA_QUATS["iso"], width=800, height=600)
            p = tempfile.mkstemp(suffix=".png")[1]
            t = time.monotonic(); port.render(d, sc, p); times.append(round(time.monotonic() - t, 3))
        say("render 800x600", objs, times)
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
