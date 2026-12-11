import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/fixed.FCStd')
delta = float(os.environ.get('D', '0'))
if delta:
    vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + delta; doc.recompute()
so = doc.getObject('sensor_option2'); print('D', delta, 'so2 state', so.State)
a = Part.getShape(doc.getObject('sensor_option1_unbored'), transform=True); b = Part.getShape(doc.getObject('merger_head'), transform=True)
print('max tol a', a.getTolerance(1), 'b', b.getTolerance(1))
for tol in (-1.0, 1e-6, 1e-5, 2e-5, 3e-5, 5e-5, 7e-5, 1e-4):
    r = a.fuse(b, tol); print(f'tol {tol:g}: valid {r.isValid()} solids {len(r.Solids)} vol {r.Volume:.4f}')
