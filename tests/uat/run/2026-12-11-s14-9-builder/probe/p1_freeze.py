# Probe 1: how Std_ToggleFreeze behaves on FreeCAD 26.3 GUI (selection, undo list, Modified,
# other documents). Run inside the GUI FreeCAD after the calling bracket ends (QTimer), so no
# bridge transaction is open. Writes probe/p1.json.
import json
import traceback

import FreeCAD as App
import FreeCADGui as Gui

OUT = "/repo/tests/uat/run/2026-12-11-s14-9-builder/probe/p1.json"


def snap(docs):
    return {
        d.Name: {
            "undo": list(d.UndoNames),
            "modified": Gui.getDocument(d.Name).Modified,
            "status": {o.Name: o.getStatusString() for o in d.Objects},
            "state": {o.Name: list(o.State) for o in d.Objects},
        }
        for d in docs
    }


def sel():
    return [
        (s.DocumentName, s.ObjectName, list(s.SubElementNames))
        for s in Gui.Selection.getCompleteSelection(0)
    ]


def run():
    log = {}
    try:
        d1 = App.getDocument("frzprobe")
        d2 = App.newDocument("frzother")
        b = d2.addObject("Part::Box", "B")
        d2.recompute()
        d1.recompute()
        for d in (d1, d2):
            Gui.getDocument(d.Name).Modified = False
        log["active_doc"] = App.ActiveDocument.Name
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection("frzother", "B", "Face1")
        log["human_sel"] = sel()
        log["before"] = snap([d1, d2])
        saved = Gui.Selection.getCompleteSelection(0)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection("frzprobe", "F")
        log["sel_for_cmd"] = sel()
        Gui.runCommand("Std_ToggleFreeze")
        log["after_freeze"] = snap([d1, d2])
        Gui.Selection.clearSelection()
        for s in saved:
            for sub in s.SubElementNames or [""]:
                Gui.Selection.addSelection(s.DocumentName, s.ObjectName, sub)
        log["restored_sel"] = sel()
        # Undo after the freeze: is the freeze reverted?
        if d1.UndoNames:
            d1.undo()
        log["after_undo"] = snap([d1])
        # Change an input of the frozen fuse: no rebuild expected.
        log["vol_before"] = d1.getObject("F").Shape.Volume
        d1.getObject("F").Refine = True  # F is frozen: read-only now?
    except Exception:
        log["error_set_frozen"] = traceback.format_exc().splitlines()[-1]
    try:
        d1 = App.getDocument("frzprobe")
        d1.getObject("C").Length = 30
        d1.recompute()
        log["after_input_change"] = snap([d1])
        log["vol_after"] = d1.getObject("F").Shape.Volume
        # Unfreeze.
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection("frzprobe", "F")
        Gui.runCommand("Std_ToggleFreeze")
        Gui.Selection.clearSelection()
        log["after_unfreeze_F"] = snap([d1])
        # Empty selection: command inactive?
        Gui.runCommand("Std_ToggleFreeze")
        log["after_empty_cmd"] = snap([d1])
        # Selection gate rejecting everything: does addSelection still select?
        Gui.Selection.addSelectionGate("SELECT Part::Cylinder")
        Gui.Selection.addSelection("frzprobe", "C")
        log["sel_under_gate"] = sel()
        Gui.Selection.removeSelectionGate()
        Gui.Selection.clearSelection()
    except Exception:
        log["error"] = traceback.format_exc()
    with open(OUT, "w") as fh:
        json.dump(log, fh, indent=1, default=str)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(0, run)
