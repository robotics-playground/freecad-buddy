import asyncio
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
async def run(origin):
    try:
        async with streamablehttp_client("http://127.0.0.1:18765/mcp", headers={"Origin": origin}, timeout=30) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize(); tl = await s.list_tools()
                print("Origin", origin, "-> tools/list count", len(tl.tools))
    except Exception as e: print("Origin", origin, "FAILED", type(e).__name__, str(e)[:200])
asyncio.run(run("https://attacker.example")); asyncio.run(run("http://localhost:3000"))
