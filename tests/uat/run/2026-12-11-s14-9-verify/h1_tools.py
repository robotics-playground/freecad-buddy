import asyncio, sys
sys.path.insert(0, "scripts/automation")
import run_mcp_e2e as e
from mcp import ClientSession
from mcp.client.stdio import stdio_client

async def main():
    async with stdio_client(e.server_parameters()) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            names = sorted(t.name for t in (await s.list_tools()).tools)
            print(len(names), "tools; freeze:", [n for n in names if "freeze" in n])
asyncio.run(main())
