import sys, os, subprocess, json
ADDON=subprocess.run(["fcb-freecad","userdir"],capture_output=True,text=True).stdout.strip()+"/Mod/FreeCADBuddy"
sys.path.insert(0,ADDON)
from freecad_buddy.adapters.rpc_dispatch import MethodRegistry, RpcMethod
from freecad_buddy.usecases.shim import *  # noqa
reg=MethodRegistry()
def boom(**k): raise RuntimeError("planted")
def bad(**k):
    from freecad_buddy.usecases.documents import ValidationError
    raise ValidationError("client")
reg.register(RpcMethod(name="boom",handler=boom)); reg.register(RpcMethod(name="bad",handler=bad))
for n in ("boom","bad"):
    e=reg.dispatch(n,{}); d=e["detail"]; print(n,e["status"],d["code"],"unexpected" in d["data"],d["data"].get("unexpected"),d["data"]["exception"],len(d["data"]["traceback"]))
