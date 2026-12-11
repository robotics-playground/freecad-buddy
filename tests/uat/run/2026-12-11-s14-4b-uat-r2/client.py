import asyncio, json, os, subprocess, sys, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

RUN = os.environ["RUN_DIR"]; EV = RUN + "/evidence"
OUT = open(RUN + "/client-log.jsonl", "w")
def log(**k):
    OUT.write(json.dumps(k, default=str) + "\n"); OUT.flush()

def env_of(res):
    for c in res.content:
        if getattr(c, "text", None):
            try:
                d = json.loads(c.text)
                if isinstance(d, dict) and "status" in d: return d
            except Exception: pass
    return {"raw": [getattr(c, "text", None) for c in res.content], "sc": res.structuredContent}

async def call(s, name, args, label):
    t = time.monotonic(); r = await s.call_tool(name, args); e = time.monotonic() - t
    d = env_of(r); log(label=label, elapsed=round(e, 2), at=round(time.monotonic() - T0[0], 2), envelope=d, sc=r.structuredContent)
    return d, r, e

def sh(c): return subprocess.run(c, shell=True, capture_output=True, text=True).stdout.strip()
T0 = [0]
async def waitfile(p):
    while not os.path.exists(p): await asyncio.sleep(1)

async def main():
    params = StdioServerParameters(command="bash",
        args=[os.environ["FCB_PYTHON"], "-m", "freecad_buddy.hosts.main", "serve", "--transport", "stdio", "--mode", "inline"],
        env={**os.environ, "FREECAD_BUDDY_AUDIT_LOG": EV + "/tc-10-07-audit.jsonl"})
    with open(EV + "/tc-10-07-server.stderr.log", "w") as err:
        async with stdio_client(params, errlog=err) as (rd, wr):
            async with ClientSession(rd, wr) as s:
                await s.initialize()
                tools = [t.name for t in (await s.list_tools()).tools]
                log(label="tools", has_script_exec="script_exec" in tools, n=len(tools))
                g = "/repo/benchmarks/g0/golden-models/"
                d, *_ = await call(s, "document_open", {"path": g + "box-10-20-30.FCStd"}, "open D")
                D = d["structured_content"]["doc"]
                e, *_ = await call(s, "document_open", {"path": g + "cylinder-r5-h20.FCStd"}, "open E")
                E = e["structured_content"]["doc"]
                ps = sh("docker exec fcb-desktop ps -eo pid,ppid,args | grep headless.worker | grep -v grep")
                log(label="ps", ps=ps)
                wpid = ps.split()[0]
                code = "import time, Part\nend = time.monotonic() + 75\nwhile time.monotonic() < end:\n    Part.makeBox(10, 10, 10).fuse(Part.makeSphere(6))\nresult = 'done'"
                T0[0] = time.monotonic()
                d, r, el = await call(s, "script_exec", {"doc": D, "code": code, "timeout_s": 30}, "script_exec")
                c1 = sh(f"docker exec -u cua fcb-desktop ps -o cputimes= -p {wpid}")
                await asyncio.sleep(3)
                c2 = sh(f"docker exec -u cua fcb-desktop ps -o cputimes= -p {wpid}")
                log(label="cpu", c1=c1, c2=c2)
                q = {"doc": E, "object": "Cylinder"}
                await call(s, "query_object", q, "probe1")
                await asyncio.sleep(max(0, 65 - (time.monotonic() - T0[0])))
                await call(s, "query_object", q, "probe2")
                log(label="worker alive after probe2", ps=sh(f"docker exec -u cua fcb-desktop ps -p {wpid} -o pid="))
                await asyncio.sleep(max(0, 85 - (time.monotonic() - T0[0])))
                await call(s, "query_object", q, "probe3")
                open(RUN + "/phase07.done", "w").write("x")
                await waitfile(RUN + "/go08")
                for nm, h in (("D", D), ("E", E)):
                    c = f"open(r'/repo/tests/uat/run/2026-12-11-s14-4b-uat-r2/evidence/tc-10-08-{nm}.marker', 'w').write('x'); result = 'ran'"
                    await call(s, "script_exec", {"doc": h, "code": c, "timeout_s": 30}, f"08 mutate {nm}")
                open(RUN + "/phase08.done", "w").write("x")
                await waitfile(RUN + "/finish")
asyncio.run(main())
