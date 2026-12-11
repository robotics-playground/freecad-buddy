# Probe 2 (after probe 1): how Std_ToggleFreeze behaves on FreeCAD 26.3 GUI (selection, undo list, Modified,
# other documents). Run inside the GUI FreeCAD after the calling bracket ends (QTimer), so no
# bridge transaction is open. Writes probe/p2.json.
import json
import traceback

import FreeCAD as App
import FreeCADGui as Gui

OUT = "/repo/tests/uat/run/2026-12-11-s14-9-builder/probe/p2.json"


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
    d1 = App.getDocument("frzprobe")
    try:
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection("frzprobe", "F")
        Gui.runCommand("Std_ToggleFreeze")
        Gui.Selection.clearSelection()
        log["frozen"] = snap([d1])
        log["vol_before"] = d1.getObject("F").Shape.Volume
        try:
            d1.getObject("F").Refine = True
            log["write_frozen"] = "accepted"
        except Exception:
            log["write_frozen"] = traceback.format_exc().splitlines()[-1]
        d1.openTransaction("edit C")
        d1.getObject("C").Length = 30
        d1.commitTransaction()
        d1.recompute()
        log["after_input_change"] = snap([d1])
        log["vol_after"] = d1.getObject("F").Shape.Volume
        d1.undo()
        d1.recompute()
        log["after_undo_of_edit"] = snap([d1])
        d1.openTransaction("abort me")
        d1.getObject("C").Length = 40
        d1.abortTransaction()
        d1.recompute()
        log["after_abort"] = snap([d1])
        Gui.Selection.addSelection("frzprobe", "F")
        Gui.runCommand("Std_ToggleFreeze")
        Gui.Selection.clearSelection()
        log["after_unfreeze_F"] = snap([d1])
        Gui.runCommand("Std_ToggleFreeze")
        log["after_empty_cmd"] = snap([d1])
        Gui.Selection.addSelectionGate("SELECT Part::Cylinder")
        Gui.Selection.addSelection("frzprobe", "C")
        log["sel_under_gate"] = sel()
        Gui.Selection.removeSelectionGate()
        Gui.Selection.clearSelection()
        d1.recompute()
        log["after_recompute"] = snap([d1])
        log["vol_final"] = d1.getObject("F").Shape.Volume
    except Exception:
        log["error"] = traceback.format_exc()
    with open(OUT, "w") as fh:
        json.dump(log, fh, indent=1, default=str)


from PySide import QtCore  # noqa: E402

QtCore.QTimer.singleShot(0, run)
