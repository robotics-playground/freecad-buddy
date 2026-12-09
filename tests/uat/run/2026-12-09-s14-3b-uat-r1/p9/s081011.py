import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import os
# TC-09-08
h=begin("08","box-10-20-30")
a=r("absent",call("verify_shape",doc=h,object="Box"),100); ck=sc(a)["checks"]; print("absent checks",[(c["id"],"expected" in c) for c in ck])
r("null",call("verify_shape",doc=h,object="Box",checks=None))
b=r("empty",call("verify_shape",doc=h,object="Box",checks=[]),100); print("empty ids",[c["id"] for c in sc(b)["checks"]]==[c["id"] for c in ck], b.get("status"))
t1=call("query_tree_summary",doc=h).get("text"); print("depth absent:",t1)
r("depth null",call("query_tree_summary",doc=h,depth=None))
p1=RUN+"/evidence/tc-09-08-n.step"; p2=RUN+"/evidence/tc-09-08-n2.step"
e1=call("export_step",doc=h,path=p1,objects=["Box"]); print("export absent",e1.get("status"), json.dumps(sc(e1))[:200])
print("AP242 count", open(p1,errors="ignore").read().count("AP242"))
r("ap null",call("export_step",doc=h,path=p2,ap=None,objects=["Box"]))
print("n2 exists",os.path.exists(p2))
after("08",h,[h])
for p in (p1,p2):
    os.path.exists(p) and os.remove(p)
# TC-09-09
s=sc(call("document_create",label="TC0909Scratch")); print("scratch",s.get("doc"))
H=openm("box-10-20-30"); show_all(); print("fit",fit(H)); shot("09","before"); print("docs before",[(d["label"]) for d in sc(docs())["documents"]])
long=sc(call("document_create",label="a"*4096)) if False else call("document_create",label="a"*4096)
print("long create",long.get("status"),json.dumps(long.get("detail"))[:200])
LD=sc(long).get("doc") if long.get("status")=="OK" else None
ls=[d for d in sc(docs())["documents"]]; print("labels len",[len(d["label"]) for d in ls])
po=call("document_open",path=RUN+"/evidence/tc-09-09-"+"b"*8192+".FCStd")
print("open long path",po.get("status"),(po.get("detail") or {}).get("message","")[:80],"...len msg",len((po.get("detail") or {}).get("message","")),"has b*8192", "b"*8192 in (po.get("detail") or {}).get("message",""))
tb=(po.get("detail") or {}).get("data",{}).get("traceback",""); print("tb len",len(tb))
qo=call("query_object",doc=H,object="c"*65536)
m=(qo.get("detail") or {}).get("message",""); print("query_object",qo.get("status"),m[:30],len(m),m=="unknown object: "+"c"*65536, "tb",len((qo.get("detail") or {}).get("data",{}).get("traceback","")))
print("caps",call("query_capabilities").get("status"))
print("docs now",[d["label"][:20] for d in sc(docs())["documents"]])
open(RUN+"/p9/h09.txt","w").write(json.dumps({"H":H,"S":s.get("doc"),"L":LD}))
