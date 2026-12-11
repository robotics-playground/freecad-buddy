import sys; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
doc = App.openDocument('/tmp/sp/orig.FCStd')
saved = facts(doc)
json.dump(saved, open('/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe/saved_facts.json','w'), indent=0)
b = doc.getObject('merger_head')
print('BODY group', [o.Name for o in b.Group]); print('TIP', b.Tip.Name)
sp = doc.getObject('seat_plug')
for p in ('Profile','ReferenceAxis','Angle','Type','Reversed','Midplane','BaseFeature','Refine','AllowMultiSolid' ):
    if hasattr(sp, p): print('seat_plug.', p, getattr(sp, p))
print('touched at load', [o.Name for o in doc.Objects if 'Touched' in o.State])
mode = sys.argv[-1] if False else open('/tmp/sp/mode').read().strip()
t = time.time()
if mode == 'touchall':
    for o in doc.Objects: o.touch()
elif mode.startswith('set:'):
    _, prop, delta = mode.split(':')
    vs = doc.getObject('sensor_parameters')
    setattr(vs, prop, getattr(vs, prop).Value + float(delta))
doc.recompute()
print('recompute s', round(time.time()-t,1))
after = facts(doc)
print('PROBLEMS', problems(doc))
print('DIFF', json.dumps(diff(saved, after), indent=1))
