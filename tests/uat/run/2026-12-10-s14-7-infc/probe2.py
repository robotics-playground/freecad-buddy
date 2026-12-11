import sys
sys.path.insert(0, "/repo/src")
import FreeCAD as App
from freecad_buddy.usecases import confirm
from freecad_buddy.usecases.documents import DocumentRegistry
r = DocumentRegistry()
o = r.document_open("/repo/tests/uat/run/2026-12-10-s14-7-infc/p.FCStd")
h = o["structured_content"]["doc"]
d = r.with_document(h, lambda _h, d: d)
print("OPENSTATE", d.BoxA.State, r._unverified)
