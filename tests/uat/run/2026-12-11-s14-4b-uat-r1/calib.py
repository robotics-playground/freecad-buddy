import FreeCAD, time, sys
n = int(sys.argv[1])
d = FreeCAD.newDocument("Cal")
prev = d.addObject("Part::Sphere","S0"); prev.Radius=10
for i in range(1,n):
    s = d.addObject("Part::Sphere","S%d"%i); s.Radius=10; s.Placement.Base=FreeCAD.Vector(i*3,(i%5)*2,(i%7)*2)
    f = d.addObject("Part::Fuse","F%d"%i); f.Base=prev; f.Tool=s; prev=f
t=time.time(); d.recompute(); print(n, "recompute s", time.time()-t)
