import faulthandler, os, sys, threading, time
import FreeCAD as App
import FreeCADGui
mode = sys.argv[-1]
log = open("/tmp/pt/result.txt", "w")
def say(*a):
    log.write(" ".join(str(x) for x in a) + "\n"); log.flush()
try:
    if mode == "gui":
        FreeCADGui.showMainWindow()
    doc = App.newDocument("t")
    box = doc.addObject("Part::Box", "Box"); doc.recompute()
    state = {}
    def worker():
        t = time.monotonic()
        box.Length = 12
        state["set"] = round(time.monotonic() - t, 3)
        doc.recompute()
        state["recompute"] = round(time.monotonic() - t, 3)
    th = threading.Thread(target=worker, daemon=True); th.start()
    th.join(3)
    say("MODE", mode, "alive after 3s:", th.is_alive(), state)
    if th.is_alive():
        faulthandler.dump_traceback(file=log, all_threads=True); log.flush()
        from PySide import QtGui
        QtGui.QApplication.processEvents()
        th.join(3)
        say("after processEvents alive:", th.is_alive(), state)
except BaseException as exc:
    say("EXC", repr(exc))
finally:
    log.close(); os._exit(0)
