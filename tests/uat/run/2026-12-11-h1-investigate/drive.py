"""H1 repro with faulthandler armed. argv: mode(deferred|recompute) fh_delay_s outname"""
import asyncio, sys, time, json
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"
PATH = "/tmp/fcb-h1/bench.FCStd"
MODE, FH_DELAY, OUT = sys.argv[1], float(sys.argv[2]), sys.argv[3]
QUIET = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
T0 = time.perf_counter()

def log(*a):
    print(f"[{time.perf_counter()-T0:7.2f}] {time.strftime('%H:%M:%SZ', time.gmtime())}", *a, flush=True)

async def timed(session, tool, args):
    start = time.perf_counter()
    try:
        result = await session.call_tool(tool, args)
    except Exception as e:
        log(f"{tool}: EXC {type(e).__name__} {e} after {time.perf_counter()-start:.2f}s")
        return {}
    c = result.structuredContent or {}
    d = c.get("detail") or {}
    log(f"{tool}: {time.perf_counter()-start:.2f}s status={c.get('status')} code={d.get('code')} msg={str(d.get('message'))[:200]} data={json.dumps(d.get('data'))[:200]}")
    return c

ARM = f"""# arm faulthandler watchdog for H1
import faulthandler, sys
f = open('/tmp/fcb-h1/{OUT}', 'w')
sys.modules['__main__'].__dict__['_h1_fh_file'] = f
faulthandler.dump_traceback_later({FH_DELAY}, repeat=True, file=f)
result = 'armed'
"""

async def main():
    async with streamablehttp_client(URL, timeout=900, sse_read_timeout=900) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            if FH_DELAY > 0:
                c = await timed(session, "document_create", {"label": "H1Arm"})
                arm_doc = c["structured_content"]["doc"]
                await timed(session, "script_exec", {"doc": arm_doc, "code": ARM, "recompute": False})
                await timed(session, "document_close", {"doc": arm_doc})
            opened = await timed(session, "document_open", {"path": PATH})
            doc = opened["structured_content"]["doc"]
            await timed(session, "feature_set_parameters", {
                "doc": doc, "feature": "sensor_parameters",
                "parameters": {"leg_bottom_left_minus_x": {"value": 31.2, "unit": "mm"}},
                **({} if MODE == "legacy" else {"recompute": MODE == "recompute"}),
            })
            if QUIET:
                log(f"quiet wait {QUIET}s")
                await asyncio.sleep(QUIET)
            await timed(session, "document_list", {})
            await timed(session, "document_close", {"doc": doc})

asyncio.run(main())
