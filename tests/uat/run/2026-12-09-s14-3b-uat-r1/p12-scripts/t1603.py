import json,sys
sys.path.insert(0,'.')
from sq import m
D="fcb-doc:FaAQ94GF-DC61MSsTNqtQw"
r=m("feature_pad",{"doc":D,"body":"Body","profile":"Sketch","name":"Pad","length":{"value":30,"unit":"mm"}})
j=json.loads(r["text"][0]); print("status",j["status"],"blocks",r["nblocks"])
mu=j["structured_content"]["mutation"]; print("mutation fb",mu["fingerprint_before"]["digest"][:16])
