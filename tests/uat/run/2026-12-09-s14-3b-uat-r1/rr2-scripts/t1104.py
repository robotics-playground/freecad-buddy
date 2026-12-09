import asyncio, json, sys, re
sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/rr2-scripts")
from h1lib import *
async def main():
    async with h1(env_with(), EV+"tc-11-04-rr-server.stderr.log") as s:
        ts=await tools(s)
        names=[t.name for t in ts]
        print("count",len(names), "script_exec" in names)
        print("closed", all(t.inputSchema.get("additionalProperties") is False for t in ts))
        fam=("document_","sketch_","feature_","export_")
        mut=[n for n in names if not n.startswith(("query_","verify_","preview_"))]
        print("nonread names outside families:", [n for n in mut if not n.startswith(fam) and n not in("view_fit_viewport","script_exec")])
        h=(await call(s,"document_create",{"label":"tc11-04"}))["structured_content"]["doc"]
        for tool in ("script_exec","no_such_tool"):
            r=await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":tool,"args":{"code":"result = 1"}}})
            print(tool, json.dumps(r)[:700])
        r=await call(s,"document_list",{"bogus_key":1})
        print("extra arg:", r)
asyncio.run(main())
