import asyncio,json,sys
from pc import P
H=sys.argv[1]
BOX={"kind":"box","name":"A","length":{"value":10,"unit":"mm"},"width":{"value":10,"unit":"mm"},"height":{"value":10,"unit":"mm"}}
async def main():
    async with P() as p:
        names=lambda r:[d.get("name") for d in r["structured_content"].get("documents",[])] if "structured_content" in r else r
        l0=await p.call("document_list",{}); print("list0",json.dumps(l0)[:400])
        fp0=(await p.call("script_exec",{"doc":H,"code":"result=1","recompute":False}))["structured_content"]["fingerprint_before"]
        pv=await p.call("preview_dry_run",{"doc":H,"operation":{"tool":"feature_part_primitive","args":BOX}})
        print("preview",pv.get("status"),str(pv.get("schema_error"))[:200])
        ex=await p.call("export_step",{"doc":H,"path":"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-11-10-box.step"})
        print("export",ex.get("status"),json.dumps(ex.get("structured_content"))[:200])
        eid=ex["structured_content"].get("export_id")
        v=await p.call("verify_export_step",{"doc":H,"export_id":eid}) if eid else None
        print("verify",v and v.get("status"),json.dumps(v)[:300] if v else None)
        l1=await p.call("document_list",{}); print("list1",json.dumps(l1)[:400])
        r=await p.call("script_exec",{"doc":H,"code":"import os; from freecad_buddy.usecases.documents import temp_dir; result = (temp_dir(), sorted(os.listdir(temp_dir())))","recompute":False})
        print("tmp",r["structured_content"]["value_repr"], "fp equal", fp0==r["structured_content"]["fingerprint_before"], fp0[:8])
asyncio.run(main())
