import FreeCAD as App, sys
doc = App.openDocument('/tmp/sp/work.FCStd')
print('VERSION', App.Version()[:4])
o = doc.getObject('seat_plug')
print('seat_plug', o.TypeId, o.Label, o.State)
def show(obj, depth=0, seen=set()):
    if obj.Name in seen or depth>6: return
    seen.add(obj.Name)
    ex = [(p, e) for p, e in obj.ExpressionEngine]
    print('  '*depth + f'{obj.Name} [{obj.TypeId}] label={obj.Label} state={obj.State} exprs={ex}')
    for d in obj.OutList:
        show(d, depth+1, seen)
show(o)
print('INLIST', [x.Name for x in o.InList])
vs = doc.getObject('sensor_parameters')
print('VARSET props', [(p, getattr(vs,p)) for p in vs.PropertiesList if vs.getGroupOfProperty(p) not in ('Base',)])
