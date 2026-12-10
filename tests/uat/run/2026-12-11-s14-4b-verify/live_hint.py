"""14.4b RT-1 live check: script_exec timeout_s 5 sleeping 20 s, then reads until OK."""
import asyncio
import json
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"
T0 = time.perf_counter()


def log(*a):
    print(f"[{time.perf_counter()-T0:6.2f}]", *a, flush=True)


async def timed(session, tool, args):
    start = time.perf_counter()
    result = await session.call_tool(tool, args)
    c = result.structuredContent or {}
    d = c.get("detail") or {}
    log(f"{tool}: {time.perf_counter()-start:.2f}s status={c.get('status')} code={d.get('code')} data={json.dumps(d.get('data'))} msg={d.get('message')}")
    return c


async def main():
    async with streamablehttp_client(URL, timeout=120, sse_read_timeout=120) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            created = await timed(session, "document_create", {"label": "HintCheck"})
            doc = created["structured_content"]["doc"]
            await timed(session, "script_exec", {
                "doc": doc, "recompute": False, "timeout_s": 5,
                "code": "import time\ntime.sleep(20)\nresult = 'slept'",
            })
            for _ in range(30):
                c = await timed(session, "document_list", {})
                if c.get("status") == "OK":
                    break
                await asyncio.sleep(2)
            await timed(session, "document_close", {"doc": doc})
            await timed(session, "document_list", {})


asyncio.run(main())
