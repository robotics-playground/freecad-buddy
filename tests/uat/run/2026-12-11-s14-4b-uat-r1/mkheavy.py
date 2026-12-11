import FreeCAD
n = 100
d = FreeCAD.newDocument("Heavy")
prev = d.addObject("Part::Sphere","S0"); prev.Radius=10
for i in range(1,n):
    s = d.addObject("Part::Sphere","S%d"%i); s.Radius=10; s.Placement.Base=FreeCAD.Vector(i*3,(i%5)*2,(i%7)*2)
    f = d.addObject("Part::Fuse","F%d"%i); f.Base=prev; f.Tool=s; prev=f
d.saveAs("/repo/tests/uat/run/2026-12-11-s14-4b-uat-r1/heavy.FCStd")
