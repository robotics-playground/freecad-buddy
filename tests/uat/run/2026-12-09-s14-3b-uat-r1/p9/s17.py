import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
n=sys.argv[1]
h=sc(call("document_create",label="TC09%sBroken"%n))["doc"]
b=call("script_exec",doc=h,code=open(RUN+f"/p9/build{n}.py").read()); print("build",b.get("status"),json.dumps(b.get("structured_content"))[:300],(b.get("detail") or {}).get("message","")[:200])
g=call("verify_recompute",doc=h); print("grade",g.get("status"),g.get("text")); s=sc(g); print("verdict",s.get("verdict"),"failing",s["subject"].get("failing_objects")); 
for i,c in enumerate(s["checks"]): print(i,c["id"],c["passed"],c.get("measured"),json.dumps(c.get("detail")))
if n=="17":
    g2=call("verify_recompute",doc=h); print("again",g2.get("status"),sc(g2)["subject"].get("failing_objects"))
    o=sc(call("document_open",path=GM+"/box-10-20-30.FCStd"))["doc"]; print("clean",call("verify_recompute",doc=o).get("status")); call("document_close",doc=o)
    # clean opened another doc; reactivate ours
else:
    d=call("query_dependencies",doc=h); print("deps",d.get("status"),json.dumps(sc(d))[:300])
    d=call("query_dependencies",doc=h,object="Pad"); print("pad deps",d.get("status"),json.dumps(sc(d))[:300])
    fs=call("script_exec",doc=h,code="print(doc.getObject('Pad').getStatusString(), end='')"); print("freecad status",repr(sc(fs).get("stdout")))
print("titles",titles())
print("MCP fit",call("view_fit_viewport",doc=h).get("status"))
open(RUN+f"/p9/h{n}.txt","w").write(h)
