import FreeCAD, re, collections
d = FreeCAD.openDocument("/repo/tests/uat/run/2026-12-09-s14-3-bench/ref-copy.FCStd")
vs = d.getObject("sensor_parameters")
props = [p for p in vs.PropertiesList if vs.getTypeIdOfProperty(p) in ("App::PropertyLength","App::PropertyFloat","App::PropertyInteger","App::PropertyQuantity","App::PropertyDistance","App::PropertyAngle","App::PropertyString","App::PropertyBool")]
users = collections.defaultdict(set)
for o in d.Objects:
    for path, expr in (o.ExpressionEngine or []):
        for p in props:
            if re.search(r"\bsensor_parameters\.%s\b" % p, expr):
                users[p].add(o.Name)
print("N objects", len(d.Objects))
print("link/fuse types", collections.Counter(o.TypeId for o in d.Objects if "Link" in o.TypeId or "Fuse" in o.TypeId or "Fusion" in o.TypeId))
for p in props:
    print("PROP", p, vs.getTypeIdOfProperty(p), getattr(vs, p), sorted(users[p])[:6], len(users[p]))
