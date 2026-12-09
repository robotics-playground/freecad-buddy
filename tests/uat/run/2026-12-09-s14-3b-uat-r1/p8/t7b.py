from lib import *
import json
def msg(r): return ((r.get("text") or "")[:200] + " | " + str((r.get("detail") or {}).get("message") if isinstance(r.get("detail"),dict) else r.get("detail"))[:260] + " | st=" + str(r.get("status")))
for d in sc(call("document_list"))["documents"]: close(d["doc"])
# 20
db=new_doc("T0820B"); da=new_doc("T0820A")
print(sc(call("document_list"))); r=call("view_fit_viewport",doc=da); print("fit",r["status"],r.get("detail")); time.sleep(2); shot("20","before")
base=dict(body="Body",profile="Sketch",name="Pad",length={"value":30,"unit":"mm"})
for h in (da,db):
    r=call("preview_dry_run",doc=da,operation={"tool":"feature_pad","args":{"doc":h,**base}}); print("20 args.doc",msg(r))
print("tmp",tmp(da)); print("trees",[l for l in tree(da).splitlines() if "Pad" in l],[l for l in tree(db).splitlines() if "Pad" in l])
p=call("preview_dry_run",doc=da,operation={"tool":"feature_pad","args":base}); print("20 ok",p["status"])
r=call("feature_pad",doc=db,**base,confirm={"preview_id":sc(p)["preview_id"]}); print("20 on B",msg(r))
print(fit(da)); shot("20","after"); close(da); close(db)
