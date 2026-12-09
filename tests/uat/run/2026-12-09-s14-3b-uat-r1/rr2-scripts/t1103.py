import asyncio, json, sys
sys.path.insert(0,"/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/rr2-scripts")
from h1lib import *
AUD=EV+"tc-11-03-rr-audit.jsonl"
async def main():
    open(AUD,"w").close() if False else None
    env=env_with({"FREECAD_BUDDY_AUDIT_LOG":AUD})
    async with h1(env, EV+"tc-11-03-rr-server.stderr.log") as s:
        d=await call(s,"document_create",{"label":"tc11-03"})
        h=d["structured_content"]["doc"]
        r=await call(s,"script_exec",{"doc":h,"code":"result = doc.Name"})
        print("RESULT fp_before", r["structured_content"]["fingerprint_before"], r["status"])
asyncio.run(main())
