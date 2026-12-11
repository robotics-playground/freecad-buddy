"""Plants that send a rollback to the snapshot restore, the state FreeCAD #6031 leaves behind.

Abort restores every pattern these tests drive on FreeCAD 26.3: the document always records undo
(``Document.UndoMode`` reads 1 and a write is a no-op, ``DocumentPyImp.cpp:975-983``), so the
escalation to the snapshot restore is planted.

``abort_proof_mismatch``: the first digest comparison and the first mass-property comparison
``run_mutation`` makes after the abort both report a mismatch. Every later comparison, the proof
of the restored document included, is real.

``abort_restores_nothing``: the abort commits instead, so the document keeps the changes of the
failed op and the real read-backs (shapes, ``state_probe``, object set) see the leftover.
"""

import contextlib

from freecad_buddy.usecases import transaction


class _AbortCommits:
    """A document whose ``abortTransaction`` keeps the work, like an abort that restores nothing."""

    def __init__(self, real):
        object.__setattr__(self, "_real", real)

    def __getattr__(self, name):
        return getattr(self._real, name)

    def __setattr__(self, name, value):
        setattr(self._real, name, value)

    def abortTransaction(self):  # noqa: N802 - FreeCAD's name
        self._real.commitTransaction()


@contextlib.contextmanager
def abort_restores_nothing(registry, handle):
    """Bind ``handle`` to a document whose abort keeps the changes; the call rebinds the rest."""
    real = registry.with_document(handle, lambda _h, d: d)
    wrapper = _AbortCommits(real)
    registry.rebind(handle, wrapper)
    try:
        yield
    finally:
        # A snapshot restore rebinds the handle to the reopened document; only a handle that still
        # holds the wrapper goes back to the document it wrapped.
        try:
            if registry.with_document(handle, lambda _h, d: d) is wrapper:
                registry.rebind(handle, real)
        except Exception:  # noqa: BLE001 - a handle the body released must not hide its failure
            pass


@contextlib.contextmanager
def abort_proof_mismatch():
    real = {
        "fingerprints_equal": transaction.fingerprints_equal,
        "massprops_equal": transaction.massprops_equal,
    }
    calls = {name: 0 for name in real}

    def once_unequal(name):
        def compare(left, right):
            calls[name] += 1
            return False if calls[name] == 1 else real[name](left, right)

        return compare

    for name in real:
        setattr(transaction, name, once_unequal(name))
    try:
        yield
    finally:
        for name, function in real.items():
            setattr(transaction, name, function)
