"""Open the reference copy and run one VarSet feature_set_parameters right away; argv[1] = deferred|recompute."""
import asyncio
import sys
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"
PATH = "/tmp/fcb-verify-147a/bench/bench.FCStd"
MODE = sys.argv[1]
VALUE = float(sys.argv[2]) if len(sys.argv) > 2 else 31.2


async def timed(session, tool, args):
    start = time.perf_counter()
    result = await session.call_tool(tool, args)
    content = result.structuredContent or {}
    print(f"{tool}: {time.perf_counter() - start:.2f}s status={content.get('status')} code={(content.get('detail') or {}).get('code')}", flush=True)
    return content


async def main():
    async with streamablehttp_client(URL, timeout=900, sse_read_timeout=900) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            opened = await timed(session, "document_open", {"path": PATH})
            doc = opened["structured_content"]["doc"]
            edit = await timed(session, "feature_set_parameters", {
                "doc": doc, "feature": "sensor_parameters",
                "parameters": {"leg_bottom_left_minus_x": {"value": VALUE, "unit": "mm"}},
                "recompute": MODE == "recompute",
            })
            block = (edit.get("structured_content") or {}).get("mutation") or {}
            print("deferred:", block.get("post_verify", {}).get("deferred"), "unverified:", block.get("unverified"), "rolled_back:", block.get("rolled_back"), flush=True)
            await timed(session, "document_list", {})
            await timed(session, "document_close", {"doc": doc})


asyncio.run(main())
