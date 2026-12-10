import asyncio, json, os, sys, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
RUN = os.environ["RUN_DIR"]
def env_for(): 
    e = dict(os.environ); return e
async def call(s, name, args, tmo=400):
    t = time.monotonic()
    r = await asyncio.wait_for(s.call_tool(name, args), tmo)
    dt = time.monotonic() - t
    sc = r.structuredContent
    if sc is None:
        for c in r.content:
            try: sc = json.loads(c.text); break
            except Exception: pass
    return dt, sc
async def tc05():
    params = StdioServerParameters(command="bash", args=[os.environ["FCB_PYTHON"], "-m","freecad_buddy.hosts.main","serve","--transport","stdio","--mode","inline"], env=env_for())
    log = open(f"{RUN}/evidence/tc-10-05-server.stderr.log","w")
    out = {}
    async with stdio_client(params, errlog=log) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            dt, o = await call(s,"document_open",{"path":"/repo/tests/uat/run/2026-12-11-s14-4b-uat-r1/heavy.FCStd"}, 200)
            print("open", dt, o.get("status"), flush=True)
            h = o["structured_content"]["doc"]
            t0 = time.time()
            dt, p = await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":"feature_body_create","args":{"name":"SlowProbe"}}}, 400)
            print("PREVIEW dur", dt, "status", p.get("status"), "detail", json.dumps(p.get("detail"))[:400], flush=True)
            dt2, l = await call(s,"document_list",{})
            print("list", dt2, l.get("status"), json.dumps(l)[:300], flush=True)
            json.dump({"preview_dur":dt,"preview_status":p.get("status"),"detail":p.get("detail"),"list_status":l.get("status"),"docs":l}, open(f"{RUN}/evidence/tc-10-05-result.json","w"), indent=1)
            await call(s,"document_close",{"doc":h})
asyncio.run(tc05())
