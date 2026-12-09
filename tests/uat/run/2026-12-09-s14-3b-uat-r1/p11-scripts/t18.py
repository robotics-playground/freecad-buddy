import asyncio,json,re,subprocess
from pc import P
from h1lib import *
def box(n): return {"kind":"box","name":n,"length":{"value":5,"unit":"mm"},"width":{"value":5,"unit":"mm"},"height":{"value":5,"unit":"mm"}}
async def gui():
    async with P() as p:
        h=(await p.call("document_create",{"label":"tc11-18"}))["structured_content"]["doc"]; print("h",h)
        print("body",(await p.call("feature_body_create",{"doc":h,"name":"Body18"})).get("status"))
        print("mut",(await p.call("feature_part_primitive",{"doc":h,**box("M1")})).get("status"))
        print("prev",(await p.call("preview_dry_run",{"doc":h,"operation":{"tool":"feature_part_primitive","args":box("M2")}})).get("status"))
        shot=await p.call("query_screenshot",{"doc":h}); link=shot["structured_content"]["render"]["resource_link"]; print("shot",shot.get("status"),link)
        r=await p.call("script_exec",{"doc":h,"code":"import os; from freecad_buddy.usecases.documents import temp_dir; result = (temp_dir(), sorted(os.listdir(temp_dir())))","recompute":False}); print("list",r["structured_content"]["value_repr"])
        r=await p.call("script_exec",{"doc":h,"code":"from freecad_buddy.usecases import transaction, preview; result = (transaction.temp_snapshot_path(doc), preview._tempdoc_path())","recompute":False}); print("paths",r.get("status"),r["structured_content"]["value_repr"] if "structured_content" in r else r)
        return h,r
async def h1run():
    W=EV+"tc-11-18-workdir"
    async with h1(env_with(set={"FREECAD_BUDDY_WORKDIR":W}),EV+"tc-11-18-h1.stderr.log") as s:
        h=(await call(s,"document_create",{"label":"t"}))["structured_content"]["doc"]
        print("h1 mut",(await call(s,"feature_part_primitive",{"doc":h,**box("H1")})).get("status"))
        sh=await call(s,"query_screenshot",{"doc":h}); print("h1 shot",sh.get("status"))
    print(subprocess.run(f"ls -R {W}",shell=True,capture_output=True,text=True).stdout)
async def main():
    await gui(); await h1run()
asyncio.run(main())
