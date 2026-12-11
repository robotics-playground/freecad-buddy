import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/fixed.FCStd')
vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + 0.2; doc.recompute()
a = Part.getShape(doc.getObject('sensor_ears_and_tip_removed'), transform=True)
for n in os.environ['STEPS'].split(','):
    s = doc.getObject(n).Shape.copy()
    t = time.time(); r = a.fuse(s, 1e-4)
    print(f'{n:24s} fuse1e-4 valid {r.isValid()} solids {len(r.Solids)} vol {r.Volume:.3f} expect {a.Volume + s.Volume - a.common(s).Volume:.3f} ({time.time()-t:.0f}s)', flush=True)
sp = doc.getObject('seat_plug'); tool = sp.AddSubShape.copy(); tool.Placement = sp.Placement.multiply(tool.Placement)
print('seat_plug tool bb', tool.BoundBox, 'vol', tool.Volume, flush=True)
r = a.fuse(tool, 1e-4); print('sensor + seat_plug tool only: valid', r.isValid(), 'solids', len(r.Solids), flush=True)
