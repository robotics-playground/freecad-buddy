from lib import *
import json
def msg(r): return ((r.get("text") or "")[:200] + " | " + str((r.get("detail") or {}).get("message") if isinstance(r.get("detail"),dict) else r.get("detail"))[:260] + " | st=" + str(r.get("status")))
def prev(doc,tool,args): return call("preview_dry_run",doc=doc,operation={"tool":tool,"args":args})
doc=new_doc("T0817",pad=True)
p,r,t=apply(doc,"feature_fillet",{"body":"Body","base":"Pad","name":"Fillet","edges":[{"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}],"radius":{"value":2,"unit":"mm"}}); print("fillet",r["status"])
print(tree(doc,4)); print(fit(doc)); shot("17","before")
L={"value":5,"unit":"mm"}
E1={"kind":"mapped_name","object":"Pad","mapped_name":"Edge1"}
calls={
"feature_pad":dict(body="Body",profile="Sketch",name="Pad2",length={"value":30,"unit":"mm"}),
"feature_pocket":dict(body="Body",profile="Sketch",name="Pocket",length=L),
"feature_revolve":dict(body="Body",profile="Sketch",name="Rev",axis={"kind":"sketch_axis","axis":"H_Axis"}),
"feature_loft":dict(body="Body",profile="Sketch",sections=["Sketch"],name="Loft"),
"feature_sweep":dict(body="Body",profile="Sketch",spine="Sketch",name="Sweep"),
"feature_hole":dict(body="Body",profile="Sketch",name="Hole",diameter=L),
"feature_fillet":dict(body="Body",base="Pad",name="Fillet2",edges=[E1],radius={"value":1,"unit":"mm"}),
"feature_chamfer":dict(body="Body",base="Pad",name="Chamfer",edges=[E1],size={"value":1,"unit":"mm"}),
"feature_pattern":dict(body="Body",name="Pattern",kind="linear",originals=["Pad"],direction={"kind":"axis","axis":"X"},length=L,occurrences=2),
"feature_mirror":dict(body="Body",name="Mirror",mirror_plane={"kind":"origin_plane","plane":"XY"},originals=["Pad"]),
"feature_datum":dict(body="Body",name="Datum",kind="plane",attachment={"kind":"origin_plane","plane":"XY"}),
"feature_body_create":dict(name="Body2"),
"feature_set_parameters":dict(feature="Pad",parameters={"Length":{"value":31,"unit":"mm"}}),
"feature_part_primitive":dict(kind="box",name="Box",length=L,width=L,height=L),
"feature_part_boolean":dict(operation="fuse",base="Pad",tools=["Pad"],name="Bool"),
"feature_parameters_define":dict(varset="VarSet",parameters=[{"name":"w","value":{"value":1,"unit":"mm"}}]),
"feature_set_expression":dict(expressions=[{"object":"Pad","property":"Length","expression":"5 mm"}]),
"document_object_delete":dict(objects=["Pad"]),
"sketch_create":dict(name="Sketch2",plane="XZ"),
"sketch_add_geometry":dict(sketch="Sketch",geometry=[{"kind":"line_segment","start":[0,0],"end":[1,1]}]),
"sketch_remove_geometry":dict(sketch="Sketch",geo_ids=[0]),
"sketch_add_constraint":dict(sketch="Sketch",constraints=[{"type":"Horizontal","first":0}]),
"sketch_remove_constraint":dict(sketch="Sketch",constraints=[1]),
"sketch_set_datum":dict(sketch="Sketch",constraint="Width",value={"value":30,"unit":"mm"}),
"sketch_toggle_construction":dict(sketch="Sketch",geo_ids=[0]),
"sketch_add_external_geometry":dict(sketch="Sketch",edge=E1),
}
MSG="this mutation requires a confirm; call preview_dry_run and pass the preview_id it returns as confirm.preview_id"
sch=json.load(open(RUN+"/p8/schemas.json"))
gated=sorted(n for n,s in sch.items() if "confirm" in s["properties"])
print("gated count",len(gated), [g for g in gated if g not in calls])
ok=0
for n in gated:
    r=call(n,doc=doc,**calls[n]); m=msg(r); same=MSG in m
    ok+=same
    if not same: print("17 DIFF",n,m)
print("17 identical msg",ok,"of",len(gated))
r=call("feature_pad",doc=doc,**calls["feature_pad"],confirm=None); print("17 null",msg(r))
print(tree(doc,4)==tree(doc,4), len(tree(doc,4).splitlines()))
print(fit(doc)); shot("17","after")
