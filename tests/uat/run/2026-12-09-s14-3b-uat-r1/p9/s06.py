import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import os
a=json.load(open(RUN+"/p9/rect6.json")); a.pop("doc")
h=sc(call("document_create",label="TC0906"))["doc"]
call("feature_body_create",doc=h,name="Body"); call("sketch_create",doc=h,name="Sketch",plane="XY",body="Body")
show("addgeo",call("sketch_add_geometry",doc=h,**a),150)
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
