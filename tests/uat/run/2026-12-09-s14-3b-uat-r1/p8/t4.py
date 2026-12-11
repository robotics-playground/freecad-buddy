from lib import *
import json
def msg(r): return (r.get("text") or "")[:300] + " | " + str(r.get("detail"))[:300] + " | st=" + str(r.get("status"))
def prev(doc,tool,args): return sc(call("preview_dry_run",doc=doc,operation={"tool":tool,"args":args}))["preview_id"]
# 07
doc=new_doc("T0807"); print(fit(doc)); shot("07","before")
t=prev(doc,"feature_body_create",{"name":"Probe"})
a=call("feature_body_create",doc=doc,name="Probe",confirm={"preview_id":t}); print("07 apply",a["status"])
b=call("feature_body_create",doc=doc,name="Probe",confirm={"preview_id":t}); print("07 replay",msg(b))
print(tree(doc,2).count("Probe"), [l for l in tree(doc,2).splitlines() if "Probe" in l])
t2=prev(doc,"feature_body_create",{"name":"Probe2"}); c=call("feature_body_create",doc=doc,name="Probe2",confirm={"preview_id":t2}); print("07 probe2",c["status"])
print(fit(doc)); shot("07","after"); close(doc)
# 08
doc=new_doc("T0808"); show("vs",call("verify_sketch",doc=doc,sketch="Sketch"),120); print(fit(doc)); shot("08","before")
t=prev(doc,"feature_pad",PAD30)
r=call("feature_pocket",doc=doc,**PAD30,confirm={"preview_id":t}); print("08 pocket",msg(r))
print([l for l in tree(doc).splitlines() if "Pad" in l or "Pocket" in l]); print(fit(doc)); shot("08","refused")
r=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t}); print("08 pad",r["status"]); print(fit(doc)); shot("08","after"); close(doc)
# 09
doc=new_doc("T0809"); print(fit(doc)); shot("09","before")
t=prev(doc,"feature_pad",PAD30)
r=call("feature_pad",doc=doc,**dict(PAD30,length={"value":60,"unit":"mm"}),confirm={"preview_id":t}); print("09 60",msg(r))
print([l for l in tree(doc).splitlines() if "Pad" in l]); print(fit(doc)); shot("09","refused")
r=call("feature_pad",doc=doc,**dict(PAD30,name="Pad1"),confirm={"preview_id":t}); print("09 Pad1",msg(r))
r=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t,"elicitation_action":"accept"}); print("09 accept w/ orig",r["status"])
t3=prev(doc,"feature_pad",dict(PAD30,name="PadB"))
r=call("feature_pad",doc=doc,**dict(PAD30,name="PadB"),confirm={"preview_id":t3}); print("09 fresh",r["status"])
print(fit(doc)); shot("09","after"); close(doc)
# 10
da=new_doc("TC0810A"); db=new_doc("TC0810B")
print(sc(call("document_list")))
print(fit(db)); shot("10","before")
t=prev(da,"feature_pad",PAD30)
r=call("feature_pad",doc=db,**PAD30,confirm={"preview_id":t}); print("10",msg(r))
print("B pad?",[l for l in tree(db).splitlines() if "Pad" in l],"A pad?",[l for l in tree(da).splitlines() if "Pad" in l])
print(fit(db)); shot("10","after")
r=call("feature_pad",doc=da,**PAD30,confirm={"preview_id":t}); print("10 A",r["status"])
close(da); close(db)
