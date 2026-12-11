import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/fixed.FCStd')
vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + 0.2; doc.recompute()
mf = doc.getObject('sensor_option1_unbored'); print('MultiFuse Shapes', [(o.Name, o.TypeId) for o in mf.Shapes])
b = Part.getShape(doc.getObject('merger_head'), transform=True)
for o in mf.Shapes:
    s = Part.getShape(o, transform=True)
    if s.isNull(): print(o.Name, 'null'); continue
    c = s.common(b).Volume
    out = []
    for tol in (-1.0, 1e-4):
        r = s.fuse(b, tol); out.append(f'tol {tol:g} valid {r.isValid()} solids {len(r.Solids)} dV {(r.Volume - (s.Volume + b.Volume - c)):+.3f}')
    print(f'{o.Name} [{o.TypeId}] maxtol {s.getTolerance(1):.2e} common {c:.3f} | ' + ' | '.join(out))
    if o.TypeId == 'PartDesign::Body':
        print('   tip', o.Tip.Name, [f.Name for f in o.Group if f.isDerivedFrom('PartDesign::Feature')][-8:])
