import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import os
# TC-09-10
h=begin("10","box-10-20-30")
nest={"a":1}
for _ in range(9): nest={"a":nest}
r("deep fn",call("verify_shape",doc=h,object="Box",checks=[{"fn":nest}]),300)
r("non-object",call("verify_shape",doc=h,object="Box",checks=["expect_volume"]),300)
r("nested tol",call("verify_shape",doc=h,object="Box",checks=[{"fn":"expect_volume","expect":6000,"tol":{"rel":{"deep":{"deeper":0.001}}}}]),300)
print("survive",call("verify_shape",doc=h,object="Box").get("status"))
after("10",h,[h])
# TC-09-11
h=begin("11","box-10-20-30")
r("max0",call("query_tree_summary",doc=h,max_nodes=0)); r("max50",call("query_tree_summary",doc=h,max_nodes=50))
print("props",json.load(open(EV+"/tc-09-05-tool_surface.json"))["query_tree_summary"]["props"])
t=call("query_tree_summary",doc=h); print(t.get("text")); t=call("query_tree_summary",doc=h,depth=1); print(t.get("text"))
print([c for c in json.load(open(EV+"/tc-09-01-edge_report.json"))["checks"] if c["tool"]=="retired_max_nodes_rejected"])
after("11",h,[h])
# TC-09-12
print("listed",sc(docs())["documents"])
h=begin("12","box-10-20-30")
x=call("query_tree_summary",doc="fcb-doc:does-not-exist"); print("tree raw",x)
for t,a in [("verify_recompute",{}),("query_object",{"object":"Box"}),("document_close",{})]:
    x=call(t,doc="fcb-doc:does-not-exist",**a); print(t,x.get("status"),(x.get("detail") or {}).get("code"),(x.get("detail") or {}).get("message"))
x=call("verify_recompute",doc="not-a-handle at all"); print("malformed",x.get("status"),(x.get("detail") or {}).get("message"))
o=sc(call("document_open",path=GM+"/cylinder-r5-h20.FCStd"))["doc"]; print("other close",call("document_close",doc=o).get("status"))
x=call("query_object",doc=o,object="Cylinder"); print("stale",x.get("status"),(x.get("detail") or {}).get("message"))
x=call("document_close",doc=o); print("stale close",x.get("status"),(x.get("detail") or {}).get("message"))
x=call("document_close",doc=o); print("stale close 2",x.get("status"))
after("12",h,[h])
# TC-09-13
h=begin("13","box-10-20-30")
for t in ("query_object","query_mass_properties","query_placement","verify_shape"):
    x=call(t,doc=h,object="NoSuchObject"); print(t,x.get("status"),(x.get("detail") or {}).get("message"))
x=call("export_step",doc=h,path=RUN+"/evidence/tc-09-13-o.step",objects=["NoSuchObject"]); print("export",x.get("status"),(x.get("detail") or {}).get("message"),os.path.exists(EV+"/tc-09-13-o.step"))
x=call("query_object",doc=h,object="box"); print("case",x.get("status"),(x.get("detail") or {}).get("message"))
x=call("verify_shape",doc=h,object=""); print("empty",x.get("status"),(x.get("detail") or {}).get("message"))
print("selection",call("script_exec",doc=h,code="import FreeCADGui as G; result=[o.Name for o in G.Selection.getSelection()]").get("structured_content",{}).get("value_repr"))
after("13",h,[h])
