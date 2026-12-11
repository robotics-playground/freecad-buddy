import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import os
# TC-09-06
d=sc(call("document_create",label="TC0906")); h=d["doc"]
call("feature_body_create",doc=h,name="Body"); call("sketch_create",doc=h,name="Sketch",plane="XY",body="Body")
pts=[(0,0),(20,0),(20,20),(0,20)]
g=[{"kind":"line_segment","start":list(pts[i]),"end":list(pts[(i+1)%4])} for i in range(4)]
show("addgeo",call("sketch_add_geometry",doc=h,sketch="Sketch",geometry=g),150)
n0=len(sc(call("query_sketch_info",doc=h,sketch="Sketch"))["geometry"]); print("geom before",n0)
print("fit",fit(h)); shot("06","before")
r("empty",call("sketch_add_geometry",doc=h,sketch="Sketch",geometry=[]))
r("short",call("sketch_add_geometry",doc=h,sketch="Sketch",geometry=[{"kind":"line_segment","start":[0],"end":[10,0]}]))
r("long",call("sketch_add_geometry",doc=h,sketch="Sketch",geometry=[{"kind":"line_segment","start":[0,0,0,0],"end":[10,0]}]))
x=r("export_empty",call("export_step",doc=h,path=RUN+"/evidence/tc-09-06-e.step",objects=[]),400)
n1=len(sc(call("query_sketch_info",doc=h,sketch="Sketch"))["geometry"]); print("geom after",n1)
print("fit", fit(h)); shot("06","after"); print(titles())
os.path.exists(EV+"/tc-09-06-e.step") and os.remove(EV+"/tc-09-06-e.step")
call("document_close",doc=h)
# TC-09-07
h=begin("07","box40-hole-r5"); print(call("query_tree_summary",doc=h,depth=3).get("text"))
t0=call("query_tree_summary",doc=h,depth=1).get("text"); 
for dp in (0,-1): r(f"depth{dp}",call("query_tree_summary",doc=h,depth=dp))
x=call("query_tree_summary",doc=h,depth=2147483647); print("depth max:",x.get("text")[:300])
x=call("query_tree_summary",doc=h,depth=1); print("depth1:",x.get("text")); 
for me in (0,-1): r(f"max_edges{me}",call("query_dependencies",doc=h,max_edges=me))
x=call("query_dependencies",doc=h,max_edges=1); print("edges1", x.get("status"), json.dumps(x.get("structured_content"))[:300], x.get("text"))
for oc in (0,1):
    r(f"occ{oc}",call("feature_pattern",doc=h,body="Body",name="Pat",kind="linear",originals=["Hole"],direction={"kind":"mapped_name","object":"Sketch","mapped_name":"H_Axis"},length={"value":20,"unit":"mm"},occurrences=oc))
after("07",h,[h])
