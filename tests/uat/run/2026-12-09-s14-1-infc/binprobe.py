import sys, FreeCAD as App
p=App.ParamGet("User parameter:BaseApp/Preferences/Document")
d=App.newDocument("a"); b=d.addObject("Part::Box","B"); d.recompute()
for binary in (False, True):
    p.SetBool("SaveBinaryBrep", binary)
    path=f"/tmp/fcb-binprobe-{binary}.FCStd"
    d.saveCopy(path)
    print("OPEN binary=",binary,file=sys.stderr, flush=True)
    d2=App.openDocument(path)
    print("DONE", d2.Name, d2.getObject("B").Shape.Volume,file=sys.stderr, flush=True)
    App.closeDocument(d2.Name)
