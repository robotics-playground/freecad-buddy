from lib import *
import json
# TC-08-02
doc=new_doc("T0802",pad=True)
q1=sc(call("query_mass_properties",doc=doc,object="Pad")); print("q1",json.dumps(q1)[:300])
print("tmp0",tmp(doc)); l1=sc(call("document_list")); 
print(fit(doc)); shot("02","before")
p=call("preview_dry_run",doc=doc,operation={"tool":"feature_set_parameters","args":{"feature":"Pad","parameters":{"Length":{"value":80,"unit":"mm"}}}})
print("prev status",p["status"],sc(p)["diff"]["deltas"]["volume"])
q2=sc(call("query_mass_properties",doc=doc,object="Pad")); print("q2 eq",q1==q2, q2.get("volume") if "volume" in q2 else json.dumps(q2)[:200])
l2=sc(call("document_list")); print("list same", l1==l2, json.dumps(l2)[:300])
print("tmp",tmp(doc))
f=call("preview_dry_run",doc=doc,operation={"tool":"feature_fillet","args":{"body":"Body","base":"Pad","name":"Fillet","edges":[{"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}],"radius":{"value":500,"unit":"mm"}}})
print("fail prev",f["status"],sc(f)["diff"]["validity"]); print("tmp after fail",tmp(doc))
print(fit(doc)); shot("02","after"); close(doc)
# TC-08-03
doc=new_doc("T0803"); print(tree(doc)); print(fit(doc)); shot("03","before")
p=call("preview_dry_run",doc=doc,operation={"tool":"feature_pad","args":PAD30}); tok=sc(p)["preview_id"]
r=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":tok})
show("apply",r,900)
print("fp match", sc(r)["mutation"]["fingerprint_before"]["digest"]==sc(p)["diff"]["fingerprint_before"])
print("vol",json.dumps(sc(call("query_mass_properties",doc=doc,object="Pad")))[:200])
import re; print("tokre",bool(re.match(r"^fcb-preview:[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$",tok)))
# accept: need fresh pad -> use new name so preview differs
n2=dict(PAD30,name="Pad2"); 
p2=call("preview_dry_run",doc=doc,operation={"tool":"feature_pad","args":n2}); 
r2=call("feature_pad",doc=doc,**n2,confirm={"preview_id":sc(p2)["preview_id"],"elicitation_action":"accept"}); print("accept",r2["status"],r2.get("detail"))
print(fit(doc)); shot("03","after"); close(doc)
