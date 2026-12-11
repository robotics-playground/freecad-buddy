import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/orig.FCStd')
path = doc.getObject('outer_channel_path')
path.delGeometry([i for i, g in enumerate(path.Geometry) if g.__class__.__name__ == 'LineSegment'][0])
vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + 0.2
doc.recompute()
a = Part.getShape(doc.getObject('sensor_option1_unbored'), transform=True); b = Part.getShape(doc.getObject('merger_head'), transform=True)
bb = a.BoundBox; bb.add(b.BoundBox); auto = bb.DiagonalLength * 1e-7
print('auto fuzzy ~', auto)
for tol in (0.0, -1.0, auto, 5e-6, 2e-5):
    try:
        r = a.fuse(b, tol); 
        msg = ''
        if not r.isValid():
            try: r.check(True)
            except Exception as e: msg = str(e)[:600]
        print(f'fuse tol {tol}: valid {r.isValid()} vol {r.Volume:.4f} solids {len(r.Solids)} {msg}')
    except Exception as e: print('fuse tol', tol, 'EXC', e)
# where do a and b touch? faces of b near faces of a
c = a.common(b); print('common', c.Volume, c.BoundBox)
dist = a.distToShape(b)[0]; print('dist', dist)
