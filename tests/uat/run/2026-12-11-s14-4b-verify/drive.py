"""14.4b verify: the H1 repro (investigate-h1.md section 2) through the container GUI bridge.

document_open, long feature_set_parameters (recompute) -> TIMEOUT, a call at once, then poll
every 10 s until a call is OK. Every busy answer and the recovery are logged.
argv: none.
"""
import asyncio
import json
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"
PATH = "/tmp/fcb-h1/bench.FCStd"
T0 = time.perf_counter()


def log(*a):
    print(f"[{time.perf_counter()-T0:7.2f}] {time.strftime('%H:%M:%SZ', time.gmtime())}", *a, flush=True)


async def timed(session, tool, args):
    start = time.perf_counter()
    try:
        result = await session.call_tool(tool, args)
    except Exception as e:
        log(f"{tool}: EXC {type(e).__name__} {e}")
        return {}
    c = result.structuredContent or {}
    d = c.get("detail") or {}
    log(f"{tool}: {time.perf_counter()-start:.2f}s status={c.get('status')} code={d.get('code')} data={json.dumps(d.get('data'))[:200]} msg={str(d.get('message'))[:200]}")
    return c


async def main():
    async with streamablehttp_client(URL, timeout=900, sse_read_timeout=900) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            opened = await timed(session, "document_open", {"path": PATH})
            doc = opened["structured_content"]["doc"]
            await timed(session, "feature_set_parameters", {
                "doc": doc, "feature": "sensor_parameters",
                "parameters": {"leg_bottom_left_minus_x": {"value": 31.2, "unit": "mm"}},
                "recompute": True,
            })
            ok = None
            for _ in range(60):
                c = await timed(session, "document_list", {})
                if c.get("status") == "OK":
                    ok = c
                    break
                await asyncio.sleep(10)
            log("RESULT", "recovered" if ok else "NOT RECOVERED")
            await timed(session, "query_tree_summary", {"doc": doc})
            await timed(session, "document_list", {})
            await timed(session, "document_close", {"doc": doc})
            await timed(session, "document_list", {})


asyncio.run(main())
