import sys, zipfile
sys.path.insert(0, "/repo/src")
import FreeCAD as App
from freecad_buddy.usecases import confirm, features
from freecad_buddy.usecases.documents import DocumentRegistry
confirm.set_auto_approve(True)
r = DocumentRegistry()
h = r.document_create("p")["structured_content"]["doc"]
mm = lambda v: {"value": v, "unit": "mm"}
e = features.feature_part_primitive(r, doc=h, kind="box", name="BoxA", length=mm(10), width=mm(10), height=mm(10), recompute=False)
d = r.with_document(h, lambda _h, d: d)
print("STATE", d.BoxA.State, d.BoxA.getStatusString())
print("UNDO", list(d.UndoNames))
d.saveAs("/repo/tests/uat/run/2026-12-10-s14-7-infc/p.FCStd")
z = zipfile.ZipFile("/repo/tests/uat/run/2026-12-10-s14-7-infc/p.FCStd")
x = z.read("Document.xml").decode()
i = x.find('<Object type="Part::Box"')
print("XML", x[i:i+200])
d.BoxA.Length = 0
print("RECOMP", d.recompute(), d.BoxA.State, d.BoxA.getStatusString())
print(e["structured_content"]["mutation"]["unverified"])
