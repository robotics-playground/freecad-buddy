import asyncio, json
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
async def main():
    async with streamablehttp_client("http://127.0.0.1:8765/mcp") as (r,w,_):
        async with ClientSession(r,w) as s:
            await s.initialize()
            tl=(await s.list_tools()).tools
            json.dump({t.name:t.inputSchema for t in tl},open("/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p8/schemas.json","w"))
            c=[t.name for t in tl if "confirm" in t.inputSchema.get("properties",{})]
            print(len(tl),len(c),sorted(c))
asyncio.run(main())
