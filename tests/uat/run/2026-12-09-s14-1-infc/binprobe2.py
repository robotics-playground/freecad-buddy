import sys, FreeCAD as App, Part, Sketcher
p=App.ParamGet("User parameter:BaseApp/Preferences/Document")
d=App.newDocument("a")
body=d.addObject("PartDesign::Body","Body"); sk=d.addObject("Sketcher::SketchObject","Profile"); body.addObject(sk)
c=[(0,0),(20,0),(20,30),(0,30)]
for i in range(4): sk.addGeometry(Part.LineSegment(App.Vector(*c[i],0),App.Vector(*c[(i+1)%4],0)),False)
for i in range(4): sk.addConstraint(Sketcher.Constraint("Coincident",i,2,(i+1)%4,1))
pad=d.addObject("PartDesign::Pad","Pad"); body.addObject(pad); pad.Profile=sk; pad.Length=10; d.recompute()
def dump(doc):
    return {o.Name:(None if not hasattr(o,"Shape") else (o.Shape.isNull(), round(o.Shape.Volume,3) if not o.Shape.isNull() else None)) for o in doc.Objects}
print("ORIG",dump(d),file=sys.stderr)
for binary in (False,True):
    p.SetBool("SaveBinaryBrep",binary)
    path=f"/tmp/fcb-bp2-{binary}.FCStd"; d.saveCopy(path)
    print("OPEN",binary,file=sys.stderr,flush=True)
    d2=App.openDocument(path)
    print("OPENED",binary,dump(d2),file=sys.stderr,flush=True)
    import zipfile; print([ (i.filename,i.file_size) for i in zipfile.ZipFile(path).infolist()],file=sys.stderr)
    App.closeDocument(d2.Name)
print("END",file=sys.stderr,flush=True)
