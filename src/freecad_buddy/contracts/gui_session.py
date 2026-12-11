"""The GUI-session port: the human's selection, tree and modified flag, and command dispatch.

The freeze tools (AD-38) and the AD-5 bracket's restore after a proven rollback need
``FreeCADGui``, which only ``hosts/gui_addon/`` may import (AD-1). The host injects one
implementation; a host with no GUI injects ``None``. Stdlib only.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable


@runtime_checkable
class GuiSessionPort(Protocol):
    """What the freeze tools and the rollback restore read and write in the live GUI session."""

    def capture(self, document: object) -> object:
        """Return an opaque record of the GUI state a call may change.

        It holds the complete selection of every document, ``document``'s GUI ``Modified`` flag,
        and the Model tree's expanded rows and scroll position.
        """

    def restore(self, state: object, document: object, modified: bool) -> None:
        """Put the selection and the Model tree back to ``state``.

        ``document`` is the one the call ends with: a snapshot restore reopens it under another
        ``Name``, so the captured document's selection entries and flag are written to it.
        ``modified`` true also writes the captured ``Modified`` flag back. A freeze passes false:
        the file stores the freeze, so the document is changed.
        """

    def task_dialog_open(self) -> bool:
        """Whether a task dialog is open in any document (the human is editing an object).

        ``Std_ToggleFreeze`` commits the open transaction of that edit, so its Cancel would no
        longer revert it.
        """

    def select_only(self, document: object, names: list[str]) -> None:
        """Clear the selection of every document, then select exactly ``names`` in ``document``."""

    def run_command(self, name: str) -> None:
        """Run the GUI command ``name`` once, synchronously."""


__all__ = ["GuiSessionPort"]
