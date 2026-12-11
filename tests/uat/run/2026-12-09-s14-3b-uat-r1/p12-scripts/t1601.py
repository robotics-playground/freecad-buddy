import json,subprocess,os,sys
def m(tool,args):
    o=subprocess.run(["./mm.sh",tool,json.dumps(args)],capture_output=True,text=True,env={**os.environ,"MAXC":"1000000"}).stdout
    return json.loads(o.strip().splitlines()[-1])
def sc(r): return json.loads(r["text"][0])
d=sc(m("document_create",{"label":"tc16_rot"}))["structured_content"]["doc"]; print(d)
print(sc(m("feature_body_create",{"doc":d,"name":"Body"}))["status"])
print(sc(m("sketch_create",{"doc":d,"name":"Sketch","plane":"XY","body":"Body"}))["status"])
g=[{"kind":"line_segment","start":a,"end":b} for a,b in [([-10.490,-11.830],[15.490,3.170]),([15.490,3.170],[10.490,11.830]),([10.490,11.830],[-15.490,-3.170]),([-15.490,-3.170],[-10.490,-11.830])]]
c=[{"type":"Coincident","first":0,"first_pos":2,"second":1,"second_pos":1},
{"type":"Coincident","first":1,"first_pos":2,"second":2,"second_pos":1},
{"type":"Coincident","first":2,"first_pos":2,"second":3,"second_pos":1},
{"type":"Coincident","first":3,"first_pos":2,"second":0,"second_pos":1},
{"type":"Perpendicular","first":0,"second":1},{"type":"Perpendicular","first":1,"second":2},{"type":"Perpendicular","first":2,"second":3},
{"type":"Symmetric","first":0,"first_pos":1,"second":2,"second_pos":1,"third":-1,"third_pos":1},
{"type":"Distance","first":0,"value":{"value":30,"unit":"mm"}},{"type":"Distance","first":1,"value":{"value":10,"unit":"mm"}},
{"type":"Angle","first":-1,"second":0,"value":{"value":30,"unit":"deg"},"name":"tilt"}]
r=sc(m("sketch_add_geometry",{"doc":d,"sketch":"Sketch","geometry":g,"constraints":c}))
print("geom",r["status"],"dof",r["structured_content"].get("sketch_state",{}).get("dof"))
print("pad",sc(m("feature_pad",{"doc":d,"body":"Body","profile":"Sketch","name":"Pad","length":{"value":10,"unit":"mm"}}))["status"])
q=sc(m("query_mass_properties",{"doc":d,"object":"Pad"}))["structured_content"]
print("vol",q["volume"],"com",q["com"],"area",q["area"])
open('/tmp/p12_h16','w').write(d)
