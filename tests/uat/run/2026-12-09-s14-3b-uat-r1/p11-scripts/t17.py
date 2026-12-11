import asyncio,json,sys,os
from h1lib import *
from pc import P
H=sys.argv[1]
AUD="/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/audit.jsonl"
n=lambda: sum(1 for _ in open(AUD))
CODE="doc.addObject('Part::Box', 'Leak'); doc.recompute()"
async def main():
    p=EV+"tc-11-17-audit.jsonl"
    if os.path.exists(p): os.remove(p)
    async with h1(env_with(set={"FREECAD_BUDDY_SCRIPT_EXEC":"0","FREECAD_BUDDY_AUDIT_LOG":p}),EV+"tc-11-17-h1.stderr.log") as s:
        h=(await call(s,"document_create",{"label":"tc11-17"}))["structured_content"]["doc"]
        r=await call(s,"script_exec",{"doc":h,"code":CODE})
        print("H1 exec:",json.dumps(r)[:500])
        t=await s.call_tool("query_tree_summary",{"doc":h}); print("H1 tree:",[c.text for c in t.content])
    L=[json.loads(l) for l in open(p) if '"script_exec"' in l]
    print("audit",[(l["event"],l.get("verify_verdict"),l.get("code")==CODE) for l in L])
    a=n(); print("gui audit before",a)
    async with P() as c:
        print("proxy caps exec_enabled",(await c.call("query_capabilities",{}))["structured_content"]["exec_enabled"])
        r=await c.call("script_exec",{"doc":H,"code":CODE}); print("proxy exec:",json.dumps(r)[:350])
        t=await c.call("query_tree_summary",{"doc":H}); print("GUI tree:",t)
    print("gui audit after",n())
asyncio.run(main())
