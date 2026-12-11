"""Run an in-FreeCAD benchmark script outside the ``__main__`` namespace.

On FreeCAD 26.3 the first ``import FreeCAD`` of a plain Python process runs ``FreeCADInit.py`` in
the ``__main__`` namespace, and its ``Transient.cleanup`` then deletes every module that namespace
holds (``src/App/FreeCADInit.py:740``). A script started as ``__main__`` loses its own imports
and fails with ``NameError``. Re-running the file under its own stem gives it a namespace that the
cleanup does not touch.

Stdlib only: the scripts call it before they import FreeCAD.
"""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path


def rerun_outside_main(name: str, path: str, run_flag: str) -> None:
    """Re-run the script at ``path`` under its file stem when ``name`` is ``"__main__"``.

    The re-run is a scoring run: ``run_flag`` is set to ``"1"`` so the script's own opt-in check
    starts it. This process exits with the code the re-run passes to ``sys.exit``, or with 0 when
    the script returns without calling it. Any other ``name`` returns at once.

    :param name: the calling script's ``__name__``.
    :param path: the calling script's ``__file__``.
    :param run_flag: the environment variable that opts the script into a run.
    """
    if name != "__main__":
        return
    os.environ[run_flag] = "1"
    runpy.run_path(path, run_name=Path(path).stem)
    sys.exit(0)
