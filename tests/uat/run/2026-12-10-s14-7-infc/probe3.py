import sys, zipfile
sys.path.insert(0, "/repo/src")
import FreeCAD as App
src="/repo/tests/uat/run/2026-12-10-s14-7-infc/p.FCStd"
out="/repo/tests/uat/run/2026-12-10-s14-7-infc/pf.FCStd"
with zipfile.ZipFile(src) as s, zipfile.ZipFile(out,"w") as t:
    for i in s.infolist():
        d=s.read(i.filename)
        if i.filename=="Document.xml":
            x=d.decode(); m='<Object type="Part::Box" name="BoxA"'; d=x.replace(m,m+' Freeze="1"',1).encode()
        t.writestr(i,d)
d=App.openDocument(out)
o=d.BoxA
print("A", o.State, o.getStatusString(), o.isValid())
print("recompute ->", d.recompute())
print("B", o.State, o.getStatusString(), o.isValid())
o.Length=20
print("C", o.State, o.getStatusString())
print("recompute ->", d.recompute())
print("D", o.State, o.getStatusString(), o.Shape.BoundBox)
