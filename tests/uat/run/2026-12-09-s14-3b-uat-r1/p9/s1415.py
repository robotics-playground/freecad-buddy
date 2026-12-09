import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import h1lib, asyncio, os
a=json.load(open(RUN+"/p9/rect6.json")); a.pop("doc")
# TC-09-14
h=sc(call("document_create",label="TC0914"))["doc"]
call("feature_body_create",doc=h,name="Body"); call("sketch_create",doc=h,name="Sketch",plane="XY",body="Body")
show("geo",call("sketch_add_geometry",doc=h,**a),100)
show("pad",call("feature_pad",doc=h,body="Body",profile="Sketch",name="Pad",length={"value":30,"unit":"mm"}),120)
print("vs",call("verify_sketch",doc=h,sketch="Sketch").get("status"))
t0=call("query_tree_summary",doc=h,depth=3).get("text"); print(t0)
print("fit",fit(h)); shot("14","before")
for t in ("verify_sketch","query_sketch_info"):
    x=call(t,doc=h,sketch="NoSuchSketch"); print(t,x.get("status"),(x.get("detail") or {}).get("message"))
x=call("verify_sketch",doc=h,sketch="Body"); print("non-sketch",x.get("status"),(x.get("detail") or {}).get("message"))
x=call("feature_set_parameters",doc=h,feature="NoSuchFeature",parameters={"Length":{"value":12,"unit":"mm"}}); print("nofeat",x.get("status"),(x.get("detail") or {}).get("message"))
print("recompute",call("verify_recompute",doc=h).get("status")); t1=call("query_tree_summary",doc=h,depth=3).get("text"); print("same tree",t0.split("\n")[0]==t1.split("\n")[0], t1.split("\n")[0])
after("14",h,[h])
# TC-09-15
h=begin("15","box-10-20-30")
async def b(call):
    x=await call("verify_recompute",doc={"handle":"fcb-doc:x"}); print("H1",x)
    print("H1 tools",len(await call.tools()))
asyncio.run(h1lib.session("15",{},b))
x=call("verify_recompute",doc={"handle":"fcb-doc:x"}); print("H2",x)
print("H2 tools",len(M._loop and [1]) )
after("15",h,[h])
