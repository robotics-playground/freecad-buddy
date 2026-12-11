import json,sys
sys.path.insert(0,'.')
from sq import m,sc
d=sc(m("document_create",{"label":"tc16_vis"}))["structured_content"]["doc"]; print(d)
def gated(tool,args):
    pv=sc(m("preview_dry_run",{"doc":d,"operation":{"tool":tool,"args":args}}))
    if pv["status"]!="OK": print("PREVIEW",tool,pv["status"],str(pv)[:300]); return pv
    tok=pv["structured_content"]["preview_id"]
    a=dict(args); a["doc"]=d; a["confirm"]={"preview_id":tok}
    r=sc(m(tool,a)); print(tool,r["status"]); return r
gated("feature_body_create",{"name":"Body"})
gated("sketch_create",{"name":"Sketch","plane":"XY","body":"Body"})
P=[[-10,-10],[10,-10],[10,10],[-10,10]]
g=[{"kind":"line_segment","start":P[i],"end":P[(i+1)%4]} for i in range(4)]
c=[{"type":"Coincident","first":i,"first_pos":2,"second":(i+1)%4,"second_pos":1} for i in range(4)]
c+=[{"type":"Horizontal","first":0},{"type":"Horizontal","first":2},{"type":"Vertical","first":1},{"type":"Vertical","first":3},
    {"type":"Symmetric","first":0,"first_pos":1,"second":2,"second_pos":1,"third":-1,"third_pos":1},
    {"type":"DistanceX","first":0,"first_pos":1,"second":0,"second_pos":2,"value":{"value":20,"unit":"mm"}},
    {"type":"DistanceY","first":1,"first_pos":1,"second":1,"second_pos":2,"value":{"value":20,"unit":"mm"}}]
gated("sketch_add_geometry",{"sketch":"Sketch","geometry":g,"constraints":c})
gated("feature_pad",{"body":"Body","profile":"Sketch","name":"Pad","length":{"value":30,"unit":"mm"}})
open('/tmp/p12_h16d','w').write(d)
