import sys; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
import Part
doc = App.openDocument('/tmp/sp/orig.FCStd')
for n in ('center_channel_sketch','merge_slot_sketch','seat_plug_sketch','clip_undercut_sketch'):
    sk = doc.getObject(n); print(n, 'Placement', sk.Placement, 'Support', sk.AttachmentSupport)
    for g in sk.Geometry: print('   ', g)
cc = doc.getObject('center_channel'); print('center_channel Type', cc.Type, 'Length', cc.Length, 'Reversed', cc.Reversed)
oc = doc.getObject('outer_channel')
tool = oc.AddSubShape.copy(); tool.translate(App.Vector(0,0,123.22))
ax = App.Vector(-19.22, 67.21, 0); d = App.Vector(0,0,1)
t1 = tool.copy(); t1.rotate(ax, d, 90)
def rep(tag, base, t):
    try:
        r = base.cut(t); print(f'{tag}: valid={r.isValid()} removed={base.Volume - r.Volume:.6f}')
    except Exception as e: print(tag, 'EXC', e)
# bases
for n in ('neck','head_bore','square_top','head_taper','door_clearance','fitting_pockets','tube_seats','center_channel','outer_channel'):
    o = doc.getObject(n)
    if o is None: continue
    rep(f'copy1 vs {n}', o.Shape.copy(), t1)
    rep(f'copy0 vs {n}', o.Shape.copy(), tool)
# box around tool
bb = tool.BoundBox; box = Part.makeBox(40, 40, 60, App.Vector(-45, 45, 125))
rep('copy1 vs plain box', box, t1)
rep('copy0 vs plain box', box, tool)
cyl = Part.makeCylinder(1.1, 60, App.Vector(-19.22, 67.21, 120))
rep('copy1 vs box minus bore r1.1', box.cut(cyl), t1)
rep('copy0 vs box minus bore r1.1', box.cut(cyl), tool)
rep('copy1 vs box minus copy0', box.cut(tool), t1)
