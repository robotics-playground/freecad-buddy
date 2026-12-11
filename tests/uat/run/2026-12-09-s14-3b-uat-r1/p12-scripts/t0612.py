import json,subprocess,os,re,time,sys
sys.path.insert(0,'.')
import u
M="./mm.sh"
def m(tool,args):
    o=subprocess.run([M,tool,json.dumps(args)],capture_output=True,text=True,env={**os.environ,"MAXC":"100000"}).stdout
    return json.loads(o.strip().splitlines()[-1])
def sc(r): return json.loads(r["text"][0])
D=sys.argv[1]
mass0=sc(m("query_mass_properties",{"doc":D,"object":"Pad"}))["structured_content"]["volume"]
pv=sc(m("preview_dry_run",{"doc":D,"operation":{"tool":"feature_fillet","args":{"body":"Body","base":"Pad","name":"Fillet","edges":[{"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}],"radius":{"value":3,"unit":"mm"}}}}))
tok=pv["structured_content"]["preview_id"]
ap=sc(m("feature_fillet",{"doc":D,"body":"Body","base":"Pad","name":"Fillet","edges":[{"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}],"radius":{"value":3,"unit":"mm"},"confirm":{"preview_id":tok}}))
print("fillet status",ap["status"])
un=sc(m("script_exec",{"doc":D,"code":"result = list(doc.UndoNames)"}))
print("UndoNames",un["structured_content"]["value_repr"][:200])
print("Pad volume before",mass0)
