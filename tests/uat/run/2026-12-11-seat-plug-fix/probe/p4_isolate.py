import sys; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
doc = App.openDocument('/tmp/sp/orig.FCStd')
saved = facts(doc)
names = ['outer_channel','outer_channel_pattern','clip_undercut','merge_slot','merge_slot_pattern','seat_plug']
for n in names:
    o = doc.getObject(n)
    before = o.Shape.copy()
    o.recompute()  # recompute this feature alone from its (saved) inputs
    s = o.Shape
    bb = s.BoundBox
    print(f'{n}: null={s.isNull()} vol {before.Volume:.6f} -> {(s.Volume if not s.isNull() else 0):.6f} faces {len(before.Faces)}->{len(s.Faces)} bb {bb}')
    # restore saved shape for next isolated step? no: keep chain effect visible
