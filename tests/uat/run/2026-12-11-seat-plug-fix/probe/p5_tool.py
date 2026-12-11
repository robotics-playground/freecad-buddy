import sys; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/orig.FCStd')
oc = doc.getObject('outer_channel'); pat = doc.getObject('outer_channel_pattern')
saved_pat = pat.Shape.copy()
def info(tag, s):
    bb = s.BoundBox
    print(f'{tag}: type={s.ShapeType} valid={s.isValid()} solids={len(s.Solids)} faces={len(s.Faces)} vol={s.Volume:.6f} loc={s.Placement} bb=({bb.XMin:.3f},{bb.YMin:.3f},{bb.ZMin:.3f})..({bb.XMax:.3f},{bb.YMax:.3f},{bb.ZMax:.3f})')
info('saved AddSubShape', oc.AddSubShape)
for f in oc.AddSubShape.Faces: print('   face', f.Surface.__class__.__name__, round(f.Area,4), f.isValid())
oc.recompute()
info('26.3 AddSubShape', oc.AddSubShape)
for f in oc.AddSubShape.Faces: print('   face', f.Surface.__class__.__name__, round(f.Area,4), f.isValid())
chk = oc.AddSubShape.check(True) if False else None
try:
    oc.AddSubShape.check(True); print('check ok')
except Exception as e: print('check:', str(e)[:2000])
base = oc.Shape.copy()
info('base(outer_channel)', base)
pat.recompute()
info('26.3 pattern', pat.Shape); info('saved pattern', saved_pat)
# manual copies
tool = oc.AddSubShape.copy()
ax = App.Vector(-19.22, 67.21, 0); d = App.Vector(0,0,1)
for k in (1,2,3):
    t = tool.copy(); t.rotate(ax, d, 90*k)
    info(f' tool rot{90*k}', t)
    c = base.cut(t); print(f'   removed by rot{90*k} alone: {base.Volume - c.Volume:.6f}')
# which faces of new pattern are far away
for i, f in enumerate(pat.Shape.Faces):
    bb = f.BoundBox
    if bb.XMin < -40 or bb.ZMin < 120:
        print('FAR face', i, f.Surface.__class__.__name__, round(f.Area,4), bb, 'valid', f.isValid())
