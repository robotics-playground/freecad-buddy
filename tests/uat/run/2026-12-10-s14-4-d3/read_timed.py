"""Time one MCP read; the doc handle is found with document_list."""
import asyncio, time
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client("http://127.0.0.1:18765/mcp", timeout=30, sse_read_timeout=400) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            t = time.time()
            res = await s.call_tool("document_list", {})
            print("document_list", round(time.time() - t, 2), "isError", res.isError,
                  (res.content[0].text if res.content else "")[:120].replace("\n", " | "), flush=True)
asyncio.run(main())
