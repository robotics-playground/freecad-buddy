import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/fixed.FCStd')
delta = float(os.environ.get('D', '0'))
if delta:
    vs = doc.getObject('sensor_parameters'); vs.axis_minus_x = vs.axis_minus_x.Value + delta; doc.recompute()
a = Part.getShape(doc.getObject('sensor_option1_unbored'), transform=True); b = Part.getShape(doc.getObject('merger_head'), transform=True)

def planes(sh):
    out = []
    for i, f in enumerate(sh.Faces):
        if f.Surface.__class__.__name__ == 'Plane':
            n = f.Surface.Axis; n.normalize(); out.append((i, n, n.dot(f.Surface.Position), f))
    return out
def cyls(sh):
    out = []
    for i, f in enumerate(sh.Faces):
        if f.Surface.__class__.__name__ == 'Cylinder':
            out.append((i, f.Surface.Axis, f.Surface.Center, f.Surface.Radius, f))
    return out
print('auto-fuzzy bound diag', end=' ')
bb = a.BoundBox; bb.add(b.BoundBox); print(bb.DiagonalLength)
pa, pb = planes(a), planes(b)
for i, n1, d1, f1 in pa:
    for j, n2, d2, f2 in pb:
        if abs(abs(n1.dot(n2)) - 1) > 1e-9: continue
        gap = abs(d1 - d2 * (1 if n1.dot(n2) > 0 else -1))
        if gap < 2e-3:
            try: dist = f1.distToShape(f2)[0]
            except Exception: dist = -1
            if dist < 2e-3: print(f'PLANE sensor F{i+1} head F{j+1} n={n1} gap={gap:.3e} dist={dist:.3e}')
ca, cb = cyls(a), cyls(b)
for i, ax1, c1, r1, f1 in ca:
    for j, ax2, c2, r2, f2 in cb:
        if abs(abs(ax1.dot(ax2)) - 1) > 1e-9: continue
        off = (c2 - c1); off = off - ax1 * off.dot(ax1)
        if off.Length < 2e-3 and abs(r1 - r2) < 2e-3:
            print(f'CYL sensor F{i+1} head F{j+1} r {r1:.6f}/{r2:.6f} axis off {off.Length:.3e}')
