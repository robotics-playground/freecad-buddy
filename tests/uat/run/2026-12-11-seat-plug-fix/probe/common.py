import FreeCAD as App, json, time
def facts(doc):
    out = {}
    for o in doc.Objects:
        s = getattr(o, 'Shape', None)
        if s is None or not hasattr(s, 'isNull'):
            continue
        if s.isNull():
            out[o.Name] = {'null': True, 'state': o.State}
            continue
        bb = s.BoundBox
        try: vol = s.Volume
        except Exception: vol = None
        out[o.Name] = {'null': False, 'vol': vol, 'bb': [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax],
                       'solids': len(s.Solids), 'faces': len(s.Faces), 'valid': s.isValid(), 'state': o.State}
    return out
def rel(a, b):
    return abs(a - b) / max(abs(a), abs(b), 1.0)
def diff(a, b, tol=1e-6):
    bad = {}
    for n in sorted(set(a) | set(b)):
        x, y = a.get(n), b.get(n)
        if x is None or y is None: bad[n] = 'missing'; continue
        if x['null'] or y['null']:
            if x['null'] != y['null']: bad[n] = f"null {x['null']}->{y['null']}"
            continue
        r = []
        if x['solids'] != y['solids']: r.append(f"solids {x['solids']}->{y['solids']}")
        if x['vol'] is not None and y['vol'] is not None and rel(x['vol'], y['vol']) > tol: r.append(f"vol {x['vol']:.6f}->{y['vol']:.6f}")
        if any(rel(p, q) > tol for p, q in zip(x['bb'], y['bb'])): r.append(f"bb {['%.4f'%v for v in x['bb']]}->{['%.4f'%v for v in y['bb']]}")
        if r: bad[n] = '; '.join(r)
    return bad
def problems(doc):
    res = []
    for o in doc.Objects:
        st = o.State
        if 'Invalid' in st or 'Error' in st or 'Touched' in st:
            res.append((o.Name, st))
        s = getattr(o, 'Shape', None)
        if s is not None and hasattr(s,'isNull') and s.isNull() and o.TypeId.startswith('PartDesign::') and o.TypeId not in ('PartDesign::Line','PartDesign::Plane','PartDesign::Point','PartDesign::CoordinateSystem'):
            res.append((o.Name, 'NULL'))
    return res
