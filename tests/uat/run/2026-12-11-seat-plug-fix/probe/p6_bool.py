import sys, traceback; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
print('OCC', Part.OCC_VERSION)
doc = App.openDocument('/tmp/sp/orig.FCStd')
oc = doc.getObject('outer_channel'); pat = doc.getObject('outer_channel_pattern')
SAVED = 23361.015134552676
base = oc.Shape.copy()
tool = oc.AddSubShape.copy(); tool.translate(App.Vector(0,0,123.22))
ax = App.Vector(-19.22, 67.21, 0); d = App.Vector(0,0,1)
tools = []
for k in (1,2,3):
    t = tool.copy(); t.rotate(ax, d, 90*k); tools.append(t)
def rep(tag, fn):
    try:
        s = fn()
        v = s.Volume
        print(f'{tag}: valid={s.isValid()} solids={len(s.Solids)} faces={len(s.Faces)} vol={v:.6f} dV={v-SAVED:+.6f} bb={s.BoundBox}')
        return s
    except Exception as e:
        print(f'{tag}: EXC {e}')
print('tool0 removes', base.Volume - base.cut(tool).Volume, '(expect ~0, already cut)')
A = rep('A multi cut', lambda: base.cut(tools))
rep('A refined', lambda: A.removeSplitter())
def seq():
    s = base
    for t in tools: s = s.cut(t)
    return s
B = rep('B sequential', seq); rep('B refined', lambda: B.removeSplitter())
for tol in (1e-7, 1e-5, 1e-4, 1e-3):
    rep(f'C fuzzy {tol}', lambda: base.cut(tools, tol))
F = rep('tools fused', lambda: tools[0].fuse(tools[1:]))
rep('D cut fused tools', lambda: base.cut(F))
for k, t in enumerate(tools, 1):
    rep(f'single copy {k}', lambda: base.cut(t))
