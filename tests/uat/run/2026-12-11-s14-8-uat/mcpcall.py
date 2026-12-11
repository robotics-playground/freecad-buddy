"""Raw MCP caller: mcpcall.py <tool> '<json args>' [...more pairs]. Prints status/detail/key fields."""
import asyncio, json, sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main(pairs):
    async with streamablehttp_client("http://127.0.0.1:18765/mcp") as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            for tool, args in pairs:
                res = await s.call_tool(tool, json.loads(args))
                sc = res.structuredContent or {}
                print("###", tool, args[:90])
                print(json.dumps(sc, indent=1)[:3500] if sc else res.content[0].text[:2000])

pairs = list(zip(sys.argv[1::2], sys.argv[2::2]))
asyncio.run(main(pairs))
