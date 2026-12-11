import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/fixed.FCStd')
vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + 0.2; doc.recompute()
a = Part.getShape(doc.getObject('sensor_ears_and_tip_removed'), transform=True)
b = Part.getShape(doc.getObject('merger_head'), transform=True)
for j in (2, 4, 24):
    f = b.Faces[j-1]; s = f.Surface
    print('head F%d' % j, s.__class__.__name__, getattr(s, 'Radius', ''), getattr(s, 'Center', ''), f.BoundBox, flush=True)
for i in (6844, 7439, 1617, 6834):
    f = a.Faces[i-1]; print('sensor F%d' % i, f.Surface.__class__.__name__, round(f.Area, 6), f.BoundBox, flush=True)
src = doc.getObject('sensor_ears_and_tip_removed'); print('sensor cut base', src.Base.Name, src.Base.TypeId, 'tool', src.Tool.Name, src.Tool.TypeId)
