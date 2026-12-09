import asyncio,glob,json,os
from h1lib import *
from plate import *
W="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-11-11-workdir"
def cnt(pat): return len(glob.glob(f"{W}/tmp/FCB_TMP_session_*/{pat}"))
async def main():
    async with h1(env_with(set={"FREECAD_BUDDY_WORKDIR":W}),EV+"tc-11-11-h1.stderr.log") as s:
        h,st=await plate(s); print("build",st)
        base=cnt("FCB_TMP_prev_*"); print("baseline",base)
        a=await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":"feature_fillet","args":fil(h,2)}}); print("A ok-path",a.get("status"),a["structured_content"]["diff"]["validity"]["status"] if "structured_content" in a else a, cnt("FCB_TMP_prev_*"))
        b=await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":"feature_fillet","args":fil(h,50)}}); v=b["structured_content"]["diff"]["validity"]; print("B fail-path",b.get("status"),v["status"],str(v.get("explanation"))[:120],cnt("FCB_TMP_prev_*"))
        c=await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":"feature_pad","args":{"body":"PlateBody","profile":"NoSuchSketch","name":"Bad","length":{"value":5,"unit":"mm"}}}}); print("C raise-path",c.get("status"),json.dumps(c.get("detail") or c)[:260],cnt("FCB_TMP_prev_*"))
        l=await call(s,"document_list",{}); print("list",[d["name"] for d in l["structured_content"]["documents"]])
        print("names mention tmp?", any(k in json.dumps([a,b,c]) for k in ("FCB_TMP_prev_",)))
asyncio.run(main())
