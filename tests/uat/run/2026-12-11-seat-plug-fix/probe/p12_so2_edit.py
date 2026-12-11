import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/orig.FCStd')
path = doc.getObject('outer_channel_path')
path.delGeometry([i for i, g in enumerate(path.Geometry) if g.__class__.__name__ == 'LineSegment'][0])
vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + 0.2
doc.recompute()
so = doc.getObject('sensor_option2')
print('so2 state', so.State)
try:
    so.recompute(); print('recompute ok?', so.State)
except Exception as e: print('EXC', e)
for o in doc.Objects:
    if 'Invalid' in o.State or 'Error' in o.State: print('BAD', o.Name, o.TypeId, o.State, [ (o2.Name) for o2 in o.OutList][:5])
a = doc.getObject('sensor_option1_unbored').Shape; b = doc.getObject('merger_head').Shape
print('A valid', a.isValid(), a.Volume, len(a.Solids), 'B valid', b.isValid(), b.Volume, len(b.Solids))
for tol in (0, 1e-7, 1e-5, 1e-4):
    try:
        r = a.fuse(b, tol) if tol else a.fuse(b)
        print('fuse tol', tol, 'valid', r.isValid(), 'vol', r.Volume, 'solids', len(r.Solids))
    except Exception as e: print('fuse tol', tol, 'EXC', e)
c = a.common(b); print('common vol', c.Volume, 'valid', c.isValid())
# messages
import FreeCAD
for o in doc.Objects:
    if 'Invalid' in o.State:
        try: print('msg', o.Name, o.getStatusString())
        except Exception as e: print('msg err', e)
