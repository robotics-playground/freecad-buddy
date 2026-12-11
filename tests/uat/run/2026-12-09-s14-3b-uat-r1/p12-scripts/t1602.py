import json,subprocess,os,sys
sys.path.insert(0,'.')
from sq import m,sc
D="fcb-doc:yO3EUMYGe0WajKFrQ6GA5w"
pv=m("preview_dry_run",{"doc":D,"operation":{"tool":"feature_pad","args":{"body":"Body","profile":"Sketch","name":"Pad","length":{"value":30,"unit":"mm"}}}})
pj=json.loads(pv["text"][0]); print("preview op",pj["structured_content"]["diff"]["op"],"| preview text has preview_id:", "preview_id" in pj.get("text",""))
r=m("feature_pad",{"doc":D,"body":"Body","profile":"Sketch","name":"Pad","length":{"value":30,"unit":"mm"}})
t=r["text"][0]
open("../evidence/tc-16-02-apply-raw.json","w").write(t)
print("blocks",r["nblocks"],"chars",r["chars"],"newline in block","\n" in t)
j=json.loads(t)
print("compact roundtrip", json.dumps(j,separators=(",",":"),ensure_ascii=False)==t)
mu=j["structured_content"]["mutation"]
print("schema",mu.get("schema"))
print("fp keys",sorted(mu["fingerprint_before"].keys()),sorted(mu["fingerprint_after"].keys()))
print("dropped present",[k for k in ("transaction_id","verify_verdict","params_digest","snapshot_path") if k in mu])
ta=mu["post_verify"]["tnp_audit"]; print("tnp keys",sorted(ta.keys()),"PASS in findings",[f for f in ta["findings"] if f.get("verdict")=="PASS"])
print("changed",json.dumps(mu["changed"]),"before/after keys",[k for e in mu["changed"] for k in e if k in("before","after")])
