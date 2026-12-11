from lib import *
import json
# 04
doc=new_doc("T0804",pad=True); print(fit(doc)); shot("04","before")
f=call("preview_dry_run",doc=doc,operation={"tool":"feature_fillet","args":{"body":"Body","base":"Pad","name":"Fillet","edges":[{"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}],"radius":{"value":500,"unit":"mm"}}})
d=sc(f)["diff"]; print("04",f["status"],f["detail"],d["validity"]["is_valid"],d["validity"]["status"],bool(d["validity"]["explanation"]),d["deltas"]["volume"],d["new"],d["touched"],sc(f)["preview_id"] is not None)
print(sc(call("query_mass_properties",doc=doc,object="Pad"))["volume"]); print(fit(doc)); shot("04","after"); close(doc)
# 05
doc=new_doc("T0805",pad=True)
r=call("query_screenshot",doc=doc,view={"camera":"iso"}); print("qs",r["status"],"resource_link" in json.dumps(r) or r.keys())
print(fit(doc)); shot("05","before")
op={"tool":"feature_set_parameters","args":{"feature":"Pad","parameters":{"Length":{"value":40,"unit":"mm"}}}}
a=call("preview_dry_run",doc=doc,operation=op,render="off"); print("off",a["status"],sc(a)["diff"]["render"])
b=call("preview_dry_run",doc=doc,operation=op,render="auto"); print("auto",b["status"],sc(b)["diff"]["render"])
c=call("preview_dry_run",doc=doc,operation=op,render="sometimes"); print("bad",json.dumps(c)[:300])
print(fit(doc)); shot("05","after"); close(doc)
# 06
doc=new_doc("T0806"); print("undo avail probe skipped until after") 
print(fit(doc)); shot("06","before")
p,r,tok=apply(doc,"feature_pad",PAD30); fb=sc(r)["mutation"]["fingerprint_before"]; print("fb",fb)
u1=call("document_undo",doc=doc,expect_fingerprint=fb["digest"]); show("u1",u1,1500)
p,r,tok=apply(doc,"feature_pad",PAD30); fb2=sc(r)["mutation"]["fingerprint_before"]
u2=call("document_undo",doc=doc,expect_fingerprint=fb2); show("u2",u2,1500)
# no expectation: re-apply and undo
p,r,tok=apply(doc,"feature_pad",PAD30)
u3=call("document_undo",doc=doc); show("u3",u3,900)
u4=call("document_undo",doc=doc,expect_fingerprint=42); show("u4",u4,400)
print(fit(doc)); shot("06","after"); print(tree(doc)[:80]); close(doc)
