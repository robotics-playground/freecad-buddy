import sys
sys.path.insert(0, "/repo/src")
import FreeCAD as App
from freecad_buddy.usecases import confirm, features, unverified
from freecad_buddy.usecases.documents import DocumentRegistry
print(unverified.__file__)
confirm.set_auto_approve(True)
r = DocumentRegistry()
h = r.document_create("p")["structured_content"]["doc"]
mm = lambda v: {"value": v, "unit": "mm"}
e = features.feature_part_primitive(r, doc=h, kind="box", name="BoxA", length=mm(10), width=mm(10), height=mm(10), recompute=False)
print(e["status"], e["structured_content"]["mutation"].keys())
