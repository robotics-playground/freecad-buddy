import sys; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
doc = App.openDocument('/tmp/sp/orig.FCStd')
def props(n, names=None):
    o = doc.getObject(n)
    print('==', n, o.TypeId)
    for p in o.PropertiesList:
        if names and p not in names: continue
        if p in ('Shape','ExpressionEngine','Label2','Visibility','Proxy','_Body','Group','Content'): continue
        try: v = getattr(o, p)
        except Exception as e: v = e
        if hasattr(v, 'Name') and hasattr(v,'TypeId'): v = 'obj:'+v.Name
        if isinstance(v, list) and v and hasattr(v[0],'Name'): v = [x.Name for x in v]
        print('  ', p, '=', v)
for n in ('outer_channel', 'outer_channel_pattern', 'merge_slot_pattern', 'merge_slot', 'clip_undercut', 'filament_axis', 'outer_channel_path', 'outer_channel_profile'):
    props(n)
def shp(n):
    s = doc.getObject(n).Shape
    print('SHAPE', n, 'solids', len(s.Solids), 'shells', len(s.Shells), 'faces', len(s.Faces), 'vol', s.Volume, 'ShapeType', s.ShapeType)
    for i, so in enumerate(s.Solids): print('   solid', i, so.Volume, so.BoundBox)
for n in ('center_channel','outer_channel','outer_channel_pattern','clip_undercut','merge_slot','merge_slot_pattern','seat_plug'):
    shp(n)
