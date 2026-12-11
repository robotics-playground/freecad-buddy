from lib import *
import json
def msg(r): return ((r.get("text") or "")[:200] + " | " + str((r.get("detail") or {}).get("message") if isinstance(r.get("detail"),dict) else r.get("detail"))[:260] + " | st=" + str(r.get("status")))
doc=[d["doc"] for d in sc(call("document_list"))["documents"] if d["name"]=="T0817"][0]
E1={"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}; L={"value":5,"unit":"mm"}
calls={"feature_datum":dict(body="Body",name="Datum",kind="plane",attachment={"kind":"mapped_name","object":"Pad","mapped_name":"Face1"}),
"feature_mirror":dict(body="Body",name="Mirror",mirror_plane={"kind":"mapped_name","object":"Pad","mapped_name":"Face1"},originals=["Pad"]),
"feature_parameters_define":dict(varset="VarSet",parameters=[{"name":"w","type":"length","value":{"value":1,"unit":"mm"}}]),
"feature_pattern":dict(body="Body",name="Pattern",kind="linear",originals=["Pad"],direction=E1,length=L,occurrences=2),
"feature_revolve":dict(body="Body",profile="Sketch",name="Rev",axis={"kind":"mapped_name","object":"Sketch","mapped_name":"H_Axis"}),
"feature_set_expression":dict(expressions=[{"object":"Pad","path":"Length","expression":"5 mm"}])}
MSG="this mutation requires a confirm; call preview_dry_run and pass the preview_id it returns as confirm.preview_id"
t0=tree(doc,4)
for n,a in calls.items():
    m=msg(call(n,doc=doc,**a)); print("17",n,MSG in m, "" if MSG in m else m)
t1=tree(doc,4); print("tree same",t0==t1)
if t0!=t1: print(t0);print(t1)
# set boundary
print("save",call("document_save",doc=doc,path="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-08-17-save.FCStd")["status"])
print("stl",call("export_stl",doc=doc,objects=["Pad"],path="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-08-17-export.stl")["status"])
# carve-out
v0=sc(call("query_object",doc=doc,object="Fillet"))["properties"]["Visibility"]; print("V0",v0)
tr0=tree(doc,4)
r=call("feature_set_parameters",doc=doc,feature="Fillet",parameters={"Visibility":not v0}); print("carve",r["status"],sc(r)["mutation"]["changed"])
r=call("feature_set_parameters",doc=doc,feature="Fillet",parameters={"Visibility":v0}); print("restore",r["status"])
print("marks same",tree(doc,4)==tr0)
print(fit(doc)); shot("17","after2")
# sample of previewed
for n,a in [("feature_set_parameters",dict(feature="Fillet",parameters={"Radius":{"value":1,"unit":"mm"}})),("feature_body_create",dict(name="B3")),("sketch_create",dict(name="S3",plane="XZ"))]:
    p=call("preview_dry_run",doc=doc,operation={"tool":n,"args":a}); t=sc(p).get("preview_id")
    r=call(n,doc=doc,**a,confirm={"preview_id":t}); print("sample",n,p["status"],r["status"])
