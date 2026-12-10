import sys; sys.path.insert(0, "/repo/src")
import FreeCAD as App
from freecad_buddy.usecases import fingerprint as F
d = App.newDocument("P"); b = d.addObject("Part::Box","Box")
a = d.addObject("Part::LinkArrayPolar","Arr")
print(a.TypeId, [p for p in a.PropertiesList])
print([(p, a.getPropertyStatus(p)) for p in ("PlacementList","ElementCount","ElementList","ScaleList","ShowElement")])
a.LinkedObject = b
for n in ("Axis","Angle","Count","Occurrences","Center"):
    if n in a.PropertiesList: print(n, getattr(a,n))
d.recompute()
print(a.State, a.ElementCount, a.ShowElement)
