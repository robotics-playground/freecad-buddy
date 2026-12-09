import asyncio,json
from h1lib import *
BOX={"kind":"box","name":"A","length":{"value":10,"unit":"mm"},"width":{"value":10,"unit":"mm"},"height":{"value":10,"unit":"mm"}}
async def run(tag,envset,unset=()):
    audit=EV+f"tc-11-08-{tag}.jsonl"
    try: __import__('os').remove(audit)
    except FileNotFoundError: pass
    e=env_with(set={"FREECAD_BUDDY_AUDIT_LOG":audit,**envset},unset=unset)
    p=EV+f"tc-11-08-{tag}.stderr.log"
    async with h1(e,p) as s:
        h=(await call(s,"document_create",{"label":"tc11-08"}))["structured_content"]["doc"]
        r=await call(s,"feature_part_primitive",{"doc":h,**BOX})
    L=[json.loads(l) for l in open(audit)]
    ap=[l for l in L if l["event"]=="approval"]
    mut=[l for l in L if l["tool"]=="feature_part_primitive" and l["event"]!="approval"]
    err=open(p).read()
    print(tag,"status",r.get("status"),"msg",(r.get("detail") or {}).get("message") or str(r)[:300],"| warn","SECURITY: mutation auto-approve ENABLED (to require preview_id, clear Auto-approve mutations in the FreeCAD GUI: Edit > Preferences > FreeCAD Buddy, or set FREECAD_BUDDY_AUTO_APPROVE=0)" in err)
    print(" approvals",len(ap),json.dumps([{k:a.get(k) for k in("tool","approval","fingerprint_before","params_digest")} for a in ap]))
    print(" mut lines",[(m["event"],m.get("fingerprint_before"),m.get("params_digest"),m.get("verify_verdict")) for m in mut])
async def main():
    await run("approve",{},unset=("FREECAD_BUDDY_AUTO_APPROVE",))
    await run("zero",{"FREECAD_BUDDY_AUTO_APPROVE":"0"})
    await run("true",{"FREECAD_BUDDY_AUTO_APPROVE":"true"})
asyncio.run(main())
