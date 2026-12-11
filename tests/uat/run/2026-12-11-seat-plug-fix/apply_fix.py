"""Make sherpa-pico-sensor rebuild on FreeCAD 26.3 (OCC 8.0.2).

Usage, headless:  freecadcmd apply_fix.py            (reads FCB_FIX_SRC and FCB_FIX_DST)
Usage, in the GUI: run the body of `apply(doc)` on the open document, then save.

The change: `outer_channel_path` loses its 0.25 mm straight overrun line below the merge point.
On OCC 8.0.2 that overrun makes the four polar copies of `outer_channel` share an exactly
coincident cylinder and end disk on the filament axis; the boolean then drops the 90 deg and
270 deg copies and leaves invalid torus faces in `outer_channel_pattern`, and every later
feature of `merger_head` inherits the bad solid until `seat_plug` becomes a null shape. The
overrun sits inside the center bore (same 1.1 mm radius, ends above the bore bottom), so it
removes no material: the solid is the same without it. One constraint replaces the line's job
of keeping the lower arc's end vertical: the arc end point stays level with the arc center.
"""

import os

import FreeCAD as App
import Sketcher

PATH_SKETCH = "outer_channel_path"
OVERRUN_CONSTRAINT = "path_overrun"


def apply(doc):
    path = doc.getObject(PATH_SKETCH)
    constraints = path.Constraints
    overrun = next(c for c in constraints if c.Name == OVERRUN_CONSTRAINT)
    line_index = overrun.First
    if type(path.Geometry[line_index]).__name__ != "LineSegment":
        raise RuntimeError(f"{PATH_SKETCH} geometry {line_index} is not the overrun line")

    joint = next(
        c
        for c in constraints
        if c.Type == "Tangent" and line_index in (c.First, c.Second) and c.Second >= 0
    )
    if joint.Second == line_index:
        arc_index, arc_end = joint.First, joint.FirstPos
    else:
        arc_index, arc_end = joint.Second, joint.SecondPos

    path.setExpression(f".Constraints.{OVERRUN_CONSTRAINT}", None)
    path.delGeometry(line_index)
    if arc_index > line_index:
        arc_index -= 1
    path.addConstraint(Sketcher.Constraint("Horizontal", arc_index, 3, arc_index, arc_end))
    path.recompute()
    if not path.FullyConstrained:
        raise RuntimeError(f"{PATH_SKETCH} is not fully constrained after the change")


def main():
    source = os.environ["FCB_FIX_SRC"]
    target = os.environ["FCB_FIX_DST"]
    doc = App.openDocument(source)
    apply(doc)
    doc.recompute()
    failed = [o.Name for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
    if failed:
        raise RuntimeError(f"objects failed after the change: {failed}")
    doc.saveAs(target)
    print(f"apply_fix: saved {target}")


# freecadcmd does not run a script file as "__main__", so the environment selects the batch run.
if os.environ.get("FCB_FIX_SRC"):
    main()
