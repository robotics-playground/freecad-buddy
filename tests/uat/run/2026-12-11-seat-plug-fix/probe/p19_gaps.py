import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/fixed.FCStd')
d = float(os.environ.get('D', '0.2'))
vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + d; doc.recompute()
a = Part.getShape(doc.getObject('sensor_ears_and_tip_removed'), transform=True)
b = Part.getShape(doc.getObject('merger_head'), transform=True)
print('D', d, 'faces', len(a.Faces), len(b.Faces), flush=True)
hits = []
for i, fa in enumerate(a.Faces):
    ba = fa.BoundBox; ba.enlarge(1e-3)
    for j, fb in enumerate(b.Faces):
        if not ba.intersect(fb.BoundBox): continue
        dist = fa.distToShape(fb)[0]
        if dist < 5e-4:
            hits.append((dist, i + 1, fa.Surface.__class__.__name__, j + 1, fb.Surface.__class__.__name__))
for h in sorted(hits): print('PAIR dist %.3e sensor F%d %s | head F%d %s' % h, flush=True)
