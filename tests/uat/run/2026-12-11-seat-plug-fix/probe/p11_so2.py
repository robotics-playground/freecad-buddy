import sys, os; sys.path.insert(0, '/repo/tests/uat/run/2026-12-11-seat-plug-fix/probe')
from common import *
doc = App.openDocument('/tmp/sp/orig.FCStd')
so = doc.getObject('sensor_option2')
print('sensor_option2', so.TypeId, so.Label)
for p in so.PropertiesList:
    if p in ('Shape','Proxy','ExpressionEngine'): continue
    v = getattr(so, p)
    if hasattr(v,'Name'): v = 'obj:'+v.Name
    if isinstance(v, list) and v and hasattr(v[0],'Name'): v = [x.Name for x in v]
    print('  ', p, v)
print('OutList', [(o.Name, o.TypeId) for o in so.OutList])
print('InList', [o.Name for o in so.InList])
for o in so.OutList:
    if hasattr(o,'Shape') and not o.Shape.isNull(): print('   in', o.Name, o.Shape.Volume, len(o.Shape.Solids), o.Shape.BoundBox)
print('so2 saved vol', so.Shape.Volume, len(so.Shape.Solids), so.Shape.isValid())
