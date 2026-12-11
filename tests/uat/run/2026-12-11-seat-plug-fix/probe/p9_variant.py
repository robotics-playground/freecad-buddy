import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
V = open('/tmp/sp/variant').read().strip() if not os.environ.get('V') else os.environ['V']
src = os.environ.get('SRC', '/tmp/sp/orig.FCStd')
doc = App.openDocument(src)
saved = json.load(open('/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe/saved_facts.json'))
path = doc.getObject('outer_channel_path'); pipe = doc.getObject('outer_channel')
print('VARIANT', V)
if V.startswith('overrun'):
    val = float(V[len('overrun'):])
    path.setExpression('.Constraints.path_overrun', None)
    path.setDatum('path_overrun', App.Units.Quantity(f'{val} mm'))
elif V == 'nooverrun':
    idx = [i for i, g in enumerate(path.Geometry) if g.__class__.__name__ == 'LineSegment']
    print('deleting geometry', idx); path.delGeometry(idx[0])
elif V.startswith('mode:'):
    pipe.Mode = V.split(':')[1]
elif V.startswith('trans:'):
    pipe.Transition = V.split(':')[1]
for o in doc.Objects: o.touch()
t = time.time(); doc.recompute(); print('recompute s', round(time.time()-t, 1))
after = facts(doc)
print('PROBLEMS', problems(doc))
print('DIFF', json.dumps(diff(saved, after), indent=1))
for n in ('outer_channel_pattern','merge_slot_pattern','seat_plug'):
    print(n, 'valid', after[n].get('valid'), 'vol', after[n].get('vol'))
