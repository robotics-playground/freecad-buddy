from lib import *
import json
def msg(r): return ((r.get("text") or "")[:200] + " | " + str((r.get("detail") or {}).get("message") if isinstance(r.get("detail"),dict) else r.get("detail"))[:260] + " | st=" + str(r.get("status")))
for d in sc(call("document_list"))["documents"]: close(d["doc"])
# 19
doc=new_doc("T0819"); print("tmp0",tmp(doc)); print(fit(doc)); shot("19","before")
for op in [{"tool":"document_save","args":{"path":"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-08-19-save.FCStd"}},{"tool":"script_exec","args":{"code":"1"}},{"tool":"no_such_tool","args":{}},{"args":{"name":"Pad"}},{"tool":"feature_pad","args":"not an object"}]:
    r=call("preview_dry_run",doc=doc,operation=op); print("19",op.get("tool"),msg(r)[:700])
print("19 noop",msg(call("preview_dry_run",doc=doc)))
print("tmp",tmp(doc)); print(fit(doc)); shot("19","after"); close(doc)
# 20
da=new_doc("T0820A"); db=new_doc("T0820B")
print(sc(call("document_list"))); print(fit(da)); shot("20","before")
base=dict(body="Body",profile="Sketch",name="Pad",length={"value":30,"unit":"mm"})
for h in (da,db):
    r=call("preview_dry_run",doc=da,operation={"tool":"feature_pad","args":{"doc":h,**base}}); print("20 args.doc",msg(r))
print("tmp",tmp(da)); print("trees",[l for l in tree(da).splitlines() if "Pad" in l],[l for l in tree(db).splitlines() if "Pad" in l])
p=call("preview_dry_run",doc=da,operation={"tool":"feature_pad","args":base}); print("20 ok",p["status"])
r=call("feature_pad",doc=db,**base,confirm={"preview_id":sc(p)["preview_id"]}); print("20 on B",msg(r))
print(fit(da)); shot("20","after"); close(da); close(db)
