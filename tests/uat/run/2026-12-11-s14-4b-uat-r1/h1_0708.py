import asyncio, json, os, subprocess, time
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
RUN = os.environ["RUN_DIR"]; EV = f"{RUN}/evidence"; EVC = "/repo/tests/uat/run/2026-12-11-s14-4b-uat-r1/evidence"
res = {}
def sh(cmd):
    return subprocess.run(["docker","exec","-u","cua","fcb-desktop","sh","-c",cmd],capture_output=True,text=True).stdout.strip()
async def call(s, name, args, tmo=200):
    t = time.monotonic()
    r = await asyncio.wait_for(s.call_tool(name, args), tmo)
    dt = time.monotonic() - t
    sc = r.structuredContent
    if sc is None:
        for c in r.content:
            try: sc = json.loads(c.text); break
            except Exception: pass
    return dt, sc
def show(label, dt, e):
    d = e.get("detail") or {}
    print(f"[{time.monotonic()-T0:6.1f}s] {label}: dur={dt:.2f} status={e.get('status')} data={json.dumps(d.get('data'))} msg={d.get('message')!r}", flush=True)
    res[label] = {"dur": dt, "envelope": e}
async def main():
    global T0
    env = dict(os.environ); env["FREECAD_BUDDY_AUDIT_LOG"] = f"{EV}/tc-10-07-audit.jsonl"
    params = StdioServerParameters(command="bash", args=[os.environ["FCB_PYTHON"],"-m","freecad_buddy.hosts.main","serve","--transport","stdio","--mode","inline"], env=env)
    log = open(f"{EV}/tc-10-07-server.stderr.log","w")
    async with stdio_client(params, errlog=log) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            tools = [t.name for t in (await s.list_tools()).tools]
            print("script_exec in tools:", "script_exec" in tools, flush=True); res["script_exec_listed"] = "script_exec" in tools
            _, o = await call(s,"document_open",{"path":"/repo/benchmarks/g0/golden-models/box-10-20-30.FCStd"}); D = o["structured_content"]["doc"]; print("D", o["status"], D)
            _, o = await call(s,"document_open",{"path":"/repo/benchmarks/g0/golden-models/cylinder-r5-h20.FCStd"}); E = o["structured_content"]["doc"]; print("E", o["status"], E)
            wp = sh("ps -eo pid,args | grep 'hosts.headless.worker' | grep -v grep | awk '{print $1}'"); print("worker pid(s)", wp, flush=True); res["worker_pid"]=wp
            res["D"]=D; res["E"]=E
            wpid = wp.split()[0]
            code = "import time, Part\nend = time.monotonic() + 75\nwhile time.monotonic() < end:\n    Part.makeBox(10, 10, 10).fuse(Part.makeSphere(6))\nresult = 'done'"
            T0 = time.monotonic()
            dt, e = await call(s,"script_exec",{"doc":D,"code":code})
            show("script_exec_D", dt, e)
            c1 = sh(f"ps -o cputimes= -p {wpid}"); time.sleep(3); c2 = sh(f"ps -o cputimes= -p {wpid}")
            print("cpu", c1, c2, flush=True); res["cpu"]=[c1,c2]
            dt, e = await call(s,"query_object",{"doc":E,"object":"Cylinder"}); show("q1_E", dt, e)
            wait = 65 - (time.monotonic()-T0)
            if wait > 0: await asyncio.sleep(wait)
            dt, e = await call(s,"query_object",{"doc":E,"object":"Cylinder"}); show("q2_E", dt, e)
            res["worker_alive_after_escalation"] = sh(f"ps -p {wpid} -o pid=")
            print("worker alive", res["worker_alive_after_escalation"], flush=True)
            wait = 85 - (time.monotonic()-T0)
            if wait > 0: await asyncio.sleep(wait)
            dt, e = await call(s,"query_object",{"doc":E,"object":"Cylinder"}); show("q3_E", dt, e)
            json.dump(res, open(f"{EV}/tc-10-07-result.json","w"), indent=1)
            open(f"{EV}/tc-10-07-ready","w").write("1")
            # TC-10-08 on the same session; wait for GUI capture of before
            while not os.path.exists(f"{EV}/tc-10-08-go"): await asyncio.sleep(1)
            codeD = f"open(r'{EVC}/tc-10-08-D.marker', 'w').write('x'); result = 'ran'"
            dt, e = await call(s,"script_exec",{"doc":D,"code":codeD}); show("s8_D", dt, e)
            codeE = f"open(r'{EVC}/tc-10-08-E.marker', 'w').write('x'); result = 'ran'"
            dt, e = await call(s,"script_exec",{"doc":E,"code":codeE}); show("s8_E", dt, e)
            json.dump(res, open(f"{EV}/tc-10-0708-result.json","w"), indent=1)
asyncio.run(main())
