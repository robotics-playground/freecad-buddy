from h1lib import *
SETUP='''
import Part, Sketcher
from FreeCAD import Vector as V
b=doc.addObject("PartDesign::Body","PlateBody")
sk=b.newObject("Sketcher::SketchObject","PlateSketch")
sk.AttachmentSupport=[(doc.getObject("XY_Plane") or b.Origin.OriginFeatures[3],"")]
sk.MapMode="FlatFace"
pts=[V(0,0,0),V(60,0,0),V(60,40,0),V(0,40,0)]
for i in range(4): sk.addGeometry(Part.LineSegment(pts[i],pts[(i+1)%4]))
for i in range(4): sk.addConstraint(Sketcher.Constraint("Coincident",i,2,(i+1)%4,1))
sk.addConstraint(Sketcher.Constraint("Horizontal",0)); sk.addConstraint(Sketcher.Constraint("Horizontal",2))
sk.addConstraint(Sketcher.Constraint("Vertical",1)); sk.addConstraint(Sketcher.Constraint("Vertical",3))
sk.addConstraint(Sketcher.Constraint("Coincident",0,1,-1,1))
sk.addConstraint(Sketcher.Constraint("DistanceX",0,1,0,2,60)); sk.addConstraint(Sketcher.Constraint("DistanceY",1,1,1,2,40))
pad=b.newObject("PartDesign::Pad","PlatePad"); pad.Profile=sk; pad.Length=5
doc.recompute(); result=(pad.Shape.Volume,[e.Length for e in pad.Shape.Edges][:12])
'''
async def plate(s):
    h=(await call(s,"document_create",{"label":"plate"}))["structured_content"]["doc"]
    r=await call(s,"script_exec",{"doc":h,"code":SETUP})
    return h,[r.get("status"),r.get("structured_content",{}).get("value_repr") or str(r)[:300]]
def fil(h,radius,name="CornerFillet",obj="PlatePad"):
    return {"body":"PlateBody","base":"PlatePad","name":name,"edges":[{"kind":"mapped_name","object":obj,"mapped_name":e} for e in ("Edge1","Edge2","Edge5","Edge8")],"radius":{"value":radius,"unit":"mm"}}
