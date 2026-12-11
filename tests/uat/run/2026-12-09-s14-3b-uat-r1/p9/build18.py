import Part
import Sketcher
body = doc.addObject('PartDesign::Body', 'Body')
sketch = body.newObject('Sketcher::SketchObject', 'Sketch')
sketch.AttachmentSupport = [(doc.getObject('XY_Plane') or body.Origin.OriginFeatures[3], '')]
sketch.MapMode = 'FlatFace'
points = [App.Vector(0, 0, 0), App.Vector(20, 0, 0), App.Vector(20, 20, 0), App.Vector(0, 20, 0)]
for i in range(4):
    sketch.addGeometry(Part.LineSegment(points[i], points[(i + 1) % 4]))
for i in range(4):
    sketch.addConstraint(Sketcher.Constraint('Coincident', i, 2, (i + 1) % 4, 1))
pad = body.newObject('PartDesign::Pad', 'Pad')
pad.Profile = sketch
pad.Length = 10
doc.recompute()
clean_volume = pad.Shape.Volume
body.removeObject(sketch)
doc.removeObject('Sketch')
doc.recompute()
result = [clean_volume, pad.State, pad.getStatusString(), pad.Profile]