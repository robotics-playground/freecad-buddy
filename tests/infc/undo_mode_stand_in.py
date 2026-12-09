"""A document that reports an ``UndoMode`` as FreeCAD 1.1 did, for the product's UndoMode-0 paths.

FreeCAD 26.3 always records undo: ``Document.UndoMode`` reads 1 and a write does nothing
(``DocumentPyImp.cpp:975-983``). The product still handles a document that reports 0
(``shim.enable_undo``, ``script_exec``, ``features``), so the tests that need one bind a handle to
this stand-in. With ``UndoMode`` 0 it records nothing: ``UndoNames`` is empty and ``UndoCount`` 0.
"""


class UndoModeDocument:
    def __init__(self, real, undo_mode):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "UndoMode", undo_mode)

    def __getattr__(self, name):
        if not self.UndoMode and name in ("UndoNames", "UndoCount"):
            return [] if name == "UndoNames" else 0
        return getattr(self._real, name)

    def __setattr__(self, name, value):
        if name == "UndoMode":
            object.__setattr__(self, name, value)
        else:
            setattr(self._real, name, value)
