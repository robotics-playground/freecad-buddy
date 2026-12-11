import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import h1lib, asyncio, os, shutil
which=sys.argv[1]
if which=="19":
    h=begin("19","box-10-20-30")
    os.makedirs(EV+"/tc-09-19-unwritable_dir",exist_ok=True)
    async def b(call):
        x=await call("document_create",label="H119"); print("create",x.get("status")); d=x["structured_content"]["doc"]
        y=await call("document_close",doc=d); print("close",y.get("status"))
        z=await call("query_capabilities"); print("caps",z.get("status"))
        print("tools",len(await call.tools()))
    asyncio.run(h1lib.session("19",{"FREECAD_BUDDY_AUDIT_LOG":EV+"/tc-09-19-unwritable_dir"},b))
    print("stderr audit lines",open(EV+"/tc-09-19-server.stderr.log").read().count("audit write failed"))
    ap=EV+"/tc-09-19-audit.jsonl"
    async def b2(call):
        x=await call("document_create",label="H119"); d=x["structured_content"]["doc"]; print("create2",x.get("status"))
        print("close2",(await call("document_close",doc=d)).get("status")); 
    asyncio.run(h1lib.session("19b",{"FREECAD_BUDDY_AUDIT_LOG":ap},b2))
    recs=[json.loads(l) for l in open(ap)]; print("records",len(recs),[ (r.get("phase"),r.get("tool"),"verify_verdict" in r) for r in recs]); print(list(recs[0]))
    after("19",h,[h])
if which=="20":
    ap=EV+"/tc-09-20-append.jsonl"
    os.path.exists(ap) and os.remove(ap)
    h=begin("20","box-10-20-30")
    async def b(call):
        x=await call("document_create",label="H120"); d=x["structured_content"]["doc"]; print("c1",x.get("status")); shutil.copy(ap,EV+"/tc-09-20-snap_1.jsonl")
        y=await call("feature_body_create",doc=d,name="Body"); print("c2",y.get("status")); shutil.copy(ap,EV+"/tc-09-20-snap_2.jsonl")
        z=await call("document_close",doc=d); print("c3",z.get("status")); shutil.copy(ap,EV+"/tc-09-20-snap_3.jsonl")
    asyncio.run(h1lib.session("20",{"FREECAD_BUDDY_AUDIT_LOG":ap},b))
    a,b_,c=[open(EV+f"/tc-09-20-snap_{i}.jsonl").read() for i in (1,2,3)]
    print("prefix",b_.startswith(a),c.startswith(b_),len(a)<len(b_)<len(c),len(a),len(b_),len(c))
    recs=[json.loads(l) for l in open(ap)]
    print("lines",len(recs),"schemas",{r["schema"] for r in recs},[(r["event"],r["tool"],"verify_verdict" in r) for r in recs])
    nl1=a.count("\n"); print("head diff", c.split("\n")[:nl1]==a.split("\n")[:nl1])
    after("20",h,[h])
