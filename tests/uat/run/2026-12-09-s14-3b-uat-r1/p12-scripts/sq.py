import json,subprocess,os,sys
def m(tool,args):
    o=subprocess.run(["./mm.sh",tool,json.dumps(args)],capture_output=True,text=True,env={**os.environ,"MAXC":"1000000"}).stdout
    return json.loads(o.strip().splitlines()[-1])
def sc(r): return json.loads(r["text"][0])
def build_square(label):
    d=sc(m("document_create",{"label":label}))["structured_content"]["doc"]
    print(d, sc(m("feature_body_create",{"doc":d,"name":"Body"}))["status"], sc(m("sketch_create",{"doc":d,"name":"Sketch","plane":"XY","body":"Body"}))["status"])
    P=[[-10,-10],[10,-10],[10,10],[-10,10]]
    g=[{"kind":"line_segment","start":P[i],"end":P[(i+1)%4]} for i in range(4)]
    c=[{"type":"Coincident","first":i,"first_pos":2,"second":(i+1)%4,"second_pos":1} for i in range(4)]
    c+=[{"type":"Horizontal","first":0},{"type":"Horizontal","first":2},{"type":"Vertical","first":1},{"type":"Vertical","first":3},
        {"type":"Symmetric","first":0,"first_pos":1,"second":2,"second_pos":1,"third":-1,"third_pos":1},
        {"type":"DistanceX","first":0,"first_pos":1,"second":0,"second_pos":2,"value":{"value":20,"unit":"mm"}},
        {"type":"DistanceY","first":1,"first_pos":1,"second":1,"second_pos":2,"value":{"value":20,"unit":"mm"}}]
    r=sc(m("sketch_add_geometry",{"doc":d,"sketch":"Sketch","geometry":g,"constraints":c}))
    print("geom",r["status"],"dof",r["structured_content"].get("sketch_state",{}).get("dof"))
    return d
if __name__=="__main__":
    d=build_square(sys.argv[1]); open(sys.argv[2],"w").write(d)
