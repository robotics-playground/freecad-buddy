import json,sys
sys.path.insert(0,'.')
from sq import m,sc
D="fcb-doc:LDZA__8sqipxbeZdPq7k6w"
r1=m("feature_set_parameters",{"doc":D,"feature":"Pad","parameters":{"Visibility":False}})
j1=json.loads(r1["text"][0]); print("vis-only status",j1["status"],"|",str(j1.get("detail"))[:150])
r2=m("feature_set_parameters",{"doc":D,"feature":"Pad","parameters":{"Visibility":True,"Length":{"value":40,"unit":"mm"}}})
j2=json.loads(r2["text"][0]); print("mixed status",j2["status"],"|",json.dumps(j2.get("detail"))[:300])
q=sc(m("query_mass_properties",{"doc":D,"object":"Pad"}))["structured_content"]["volume"]; print("volume",q)
for l in open("../evidence/audit.jsonl"):
    j=json.loads(l)
    if j.get("doc",{}).get("handle")==D and j.get("event")=="approval" and j.get("tool")=="feature_set_parameters": print("approval",json.dumps(j.get("approval"))[:300])
