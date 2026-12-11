"""Generator for the bridge overhead reference fixture (AD-24, harness design §3.3).

Reproducible geometry, not reproducible bytes: every run builds the same objects and shapes, but
the saved file differs byte for byte.

Run with the FreeCAD Python (``fcb-py`` in the container, ``python`` with FreeCAD on the path in
the conda env)::

    python benchmarks/overhead/build_reference.py

It writes ``reference.FCStd`` beside this file: a synthetic document with one PartDesign Body (a
padded 40 x 20 x 10 mm plate with a 4 mm radius hole) and one ``App::Link`` to that Body, placed
beside it. The Link is why the fixture exists: a Link's ``Shape`` getter returns a new shape on
every read, so the fingerprint cache misses on it on every call (research E4). The document holds
no content from any other document.

A saved ``.FCStd`` is not byte-reproducible, so a rebuild changes the file's sha256: the committed
fixture, its ``fixture_sha256`` in ``budget.yaml`` and the budget change together.
"""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_BUILD_FLAG = "FREECAD_BUDDY_BUILD_OVERHEAD_REFERENCE"

from benchmarks.harness import main_guard  # noqa: E402

main_guard.rerun_outside_main(__name__, __file__, _BUILD_FLAG)

TARGET = HERE / "reference.FCStd"
PLATE_X = 40.0
PLATE_Y = 20.0
PLATE_Z = 10.0
HOLE_RADIUS = 4.0
LINK_OFFSET_X = 60.0


def _plate_sketch(sketch: object) -> None:
    """Draw the plate outline (four closed lines) and the hole (one circle) on ``sketch``."""
    import FreeCAD as App
    import Part
    import Sketcher

    corners = [
        App.Vector(0, 0, 0),
        App.Vector(PLATE_X, 0, 0),
        App.Vector(PLATE_X, PLATE_Y, 0),
        App.Vector(0, PLATE_Y, 0),
    ]
    for index, start in enumerate(corners):
        sketch.addGeometry(Part.LineSegment(start, corners[(index + 1) % 4]), False)
    for index in range(4):
        sketch.addConstraint(Sketcher.Constraint("Coincident", index, 2, (index + 1) % 4, 1))
    centre = App.Vector(PLATE_X / 2, PLATE_Y / 2, 0)
    sketch.addGeometry(Part.Circle(centre, App.Vector(0, 0, 1), HOLE_RADIUS), False)


def build(target: Path = TARGET) -> Path:
    """Build the reference document and save it to ``target``; return ``target``."""
    import FreeCAD as App

    document = App.newDocument("reference")
    try:
        body = document.addObject("PartDesign::Body", "Body")
        sketch = body.newObject("Sketcher::SketchObject", "Sketch")
        _plate_sketch(sketch)
        pad = body.newObject("PartDesign::Pad", "Pad")
        pad.Profile = sketch
        pad.Length = PLATE_Z
        link = document.addObject("App::Link", "Link")
        link.LinkedObject = body
        link.Placement = App.Placement(App.Vector(LINK_OFFSET_X, 0, 0), App.Rotation())
        document.recompute()
        invalid = [obj.Name for obj in document.Objects if not obj.isValid()]
        if invalid:
            raise RuntimeError(f"reference fixture does not recompute: {invalid}")
        document.saveAs(str(target))
    finally:
        App.closeDocument(document.Name)
    return target


def _build_requested_in(env: Mapping[str, str]) -> bool:
    """Whether ``env`` carries the explicit build opt-in."""
    return env.get(_BUILD_FLAG) == "1"


if _build_requested_in(os.environ):
    sys.stderr.write(f"wrote {build()}\n")
    sys.exit(0)
