import sys; sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p9")
from lib import *
import h1lib, asyncio
h=begin("21","box-10-20-30")
x=call("query_object",doc=h,object="Nope"); d=x["detail"]; print("INVALID",x["status"],list(d["data"]),d["data"]["exception"],len(d["data"]["traceback"])>0,len(d["data"]["traceback"]))
for code in ["raise RuntimeError('boom')","1/0"]:
    y=call("script_exec",doc=h,code=code); print("script",y.get("status"),(y.get("detail") or {}).get("code"),json.dumps((y.get("detail") or {}).get("data"))[:200])
