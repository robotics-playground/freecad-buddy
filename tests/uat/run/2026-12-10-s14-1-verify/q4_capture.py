"""Q4: keep the real rollback snapshot of one typed mutation, then document_save; host reads the zips."""
import os, shutil, sys
ROOT = "/repo/tests/uat/run/2026-12-10-s14-1-verify"
sys.path.insert(0, ROOT + "/export/src")
import FreeCAD as App
from freecad_buddy.usecases import transaction, features, confirm
from freecad_buddy.usecases.documents import DocumentRegistry
out = ROOT + "/q4"
confirm.set_auto_approve(True)
group = App.ParamGet("User parameter:BaseApp/Preferences/Document")
real_delete = transaction._delete_snapshot
def keep(path):
    shutil.copy(path, os.path.join(out, tag + "_snapshot.FCStd"))
    real_delete(path)
transaction._delete_snapshot = keep
for tag, level in (("level9", 9), ("default", None)):
    for k in ("CompressionLevel",):
        group.RemInt(k)
    group.RemBool("SaveBinaryBrep")
    if level is not None:
        group.SetInt("CompressionLevel", level)
    reg = DocumentRegistry()
    h = reg.document_create("q4_" + tag)["structured_content"]["doc"]
    _, live = reg.with_document(h, lambda hh, d: (hh, d))
    pre = live.addObject("Part::Box", "pre_box"); live.recompute()
    env = features.feature_part_primitive(reg, doc=h, kind="box", name="q4box",
        length={"value": 10, "unit": "mm"}, width={"value": 20, "unit": "mm"}, height={"value": 30, "unit": "mm"})
    print(tag, "primitive", env["status"])
    saved = reg.document_save(doc=h, path=os.path.join(out, tag + "_saved.FCStd"))
    print(tag, "save", saved["status"])
    print(tag, "keys after", "bools", group.GetBools(), "ints", group.GetInts())
    for name in list(App.listDocuments()):
        App.closeDocument(name)
