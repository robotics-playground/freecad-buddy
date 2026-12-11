import sys,json,subprocess
label=sys.argv[1]
M="/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-uat-r1/p12-scripts/mm.sh"
def m(tool,args):
    o=subprocess.run([M,tool,json.dumps(args)],capture_output=True,text=True,env={**__import__('os').environ,"MAXC":"100000"}).stdout
    return json.loads(o.strip().splitlines()[-1])
r=m("document_create",{"label":label}); d=json.loads(r["text"][0])["structured_content"]["doc"]
print(d)
def ck(r): 
    s=json.loads(r["text"][0])["status"]; print(r["tool"],s)
ck(m("feature_body_create",{"doc":d,"name":"Body"}))
ck(m("sketch_create",{"doc":d,"name":"Sketch","plane":"XY","body":"Body"}))
g=[{"kind":"line_segment","start":a,"end":b} for a,b in [([0,0],[20,0]),([20,0],[20,10]),([20,10],[0,10]),([0,10],[0,0])]]
c=[{"type":"Coincident","first":i,"first_pos":2,"second":(i+1)%4,"second_pos":1} for i in range(4)]
c+=[{"type":"Horizontal","first":0},{"type":"Horizontal","first":2},{"type":"Vertical","first":1},{"type":"Vertical","first":3},
 {"type":"Coincident","first":0,"first_pos":1,"second":-1,"second_pos":1},
 {"type":"DistanceX","first":0,"first_pos":1,"second":0,"second_pos":2,"value":{"value":20,"unit":"mm"}},
 {"type":"DistanceY","first":1,"first_pos":1,"second":1,"second_pos":2,"value":{"value":10,"unit":"mm"}}]
ck(m("sketch_add_geometry",{"doc":d,"sketch":"Sketch","geometry":g,"constraints":c}))
ck(m("feature_pad",{"doc":d,"body":"Body","profile":"Sketch","name":"Pad","length":{"value":float(sys.argv[2]),"unit":"mm"}}))
