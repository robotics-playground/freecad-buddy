import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
V = os.environ['V']; E = os.environ['E']
doc = App.openDocument('/tmp/sp/orig.FCStd')
saved = json.load(open('/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe/saved_facts.json'))
path = doc.getObject('outer_channel_path')
if V.startswith('overrun'):
    path.setExpression('.Constraints.path_overrun', None); path.setDatum('path_overrun', App.Units.Quantity(V[7:] + ' mm'))
elif V == 'nooverrun':
    path.delGeometry([i for i, g in enumerate(path.Geometry) if g.__class__.__name__ == 'LineSegment'][0])
vs = doc.getObject('sensor_parameters')
prop, delta = E.split(':'); old = getattr(vs, prop).Value
setattr(vs, prop, old + float(delta))
t = time.time(); doc.recompute(); dt = round(time.time()-t, 1)
after = facts(doc)
bad = [(n, f) for n, f in after.items() if f.get('null') and doc.getObject(n).TypeId.startswith('PartDesign::') and 'Line' not in doc.getObject(n).TypeId and 'Plane' not in doc.getObject(n).TypeId]
inval = [n for n, f in after.items() if not f.get('null') and not f.get('valid')]
mh = after['merger_head']; smh = saved['merger_head']
print(f'RESULT V={V} E={prop} {old}->{old+float(delta)} recompute={dt}s problems={problems(doc)} null={bad} invalidShapes={inval} seat_plug={after["seat_plug"].get("valid")} merger_head vol {smh["vol"]:.3f}->{mh.get("vol") or 0:.3f} solids {mh.get("solids")}')
for n in ('outer_channel_pattern','clip_undercut','merge_slot','merge_slot_pattern','seat_plug'):
    print('  ', n, 'valid', after[n].get('valid'), 'vol %.4f' % (after[n].get('vol') or 0), 'saved %.4f' % saved[n]['vol'])
