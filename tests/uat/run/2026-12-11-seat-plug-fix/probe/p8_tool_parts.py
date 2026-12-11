import sys; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/orig.FCStd')
oc = doc.getObject('outer_channel'); path = doc.getObject('outer_channel_path'); prof = doc.getObject('outer_channel_profile')
tool = oc.AddSubShape.copy(); tool.translate(App.Vector(0,0,123.22))
ax = App.Vector(-19.22, 67.21, 0); d = App.Vector(0,0,1)
box = Part.makeBox(40, 40, 60, App.Vector(-45, 45, 125))
def pair(tag, t0, ang=90):
    t1 = t0.copy(); t1.rotate(ax, d, ang)
    try:
        b0 = box.cut(t0); r = b0.cut(t1)
        exp = box.Volume - box.cut(t1).Volume
        print(f'{tag} ang={ang}: c0 removed {box.Volume-b0.Volume:.4f}; then c1 removed {b0.Volume - r.Volume:.4f} (c1 alone {exp:.4f}) valid={r.isValid()}')
    except Exception as e: print(tag, 'EXC', e)
pair('feature tool', tool)
pair('feature tool', tool, 90.01)
pair('feature tool', tool, 180)
# rebuild pipe from sketch edges (global coords)
edges = [e.copy() for e in path.Shape.Edges]
print('path edges', [(e.Curve.__class__.__name__, round(e.Length,4)) for e in edges])
circ = prof.Shape.Wires[0]
def sweep(es):
    w = Part.Wire(Part.__sortEdges__(es))
    ps = Part.BRepOffsetAPI.MakePipeShell(w); ps.add(circ); ps.build(); ps.makeSolid()
    return ps.shape()
full = sweep(edges); print('rebuilt full vol', full.Volume, 'feature tool vol', tool.Volume)
pair('rebuilt full', full)
arcs = [e for e in edges if e.Curve.__class__.__name__ != 'Line']
noover = sweep(arcs); print('no-overrun vol', noover.Volume)
pair('no overrun', noover)
# arc-only tool, then add a separate overrun cylinder
