import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import os
print("docs",docs().get("text")); shot("23","before")
h=openm("box-10-20-30")
vs=call("verify_shape",doc=h,object="Box"); print("verify_shape",vs.get("status"))
p=RUN+"/evidence/tc-09-23-g.step"
e=call("export_step",doc=h,path=p,objects=["Box"]); print("export",e.get("status")); eid=sc(e)["export_id"]
v=call("verify_export_step",doc=h,export_id=eid); print("verify_export",v.get("status"),[ (c["id"],c.get("measured"),c.get("expected")) for c in sc(v)["checks"] if "volume" in c["id"]])
show_all(); print("fit",fit(h)); shot("23","after")
t=call("script_exec",doc=h,code="import os; from freecad_buddy.usecases.documents import temp_dir; d=temp_dir(); result=[d, os.listdir(d)]"); print("temp",sc(t).get("value_repr"))
print("closing",call("document_close",doc=h).get("status")); print("docs",docs().get("text"),[d["name"] for d in sc(docs())["documents"]])
for f in os.listdir(EV):
    if f.startswith("tc-09-23-") and f.endswith((".step",".stl",".3mf")): os.remove(EV+"/"+f)
