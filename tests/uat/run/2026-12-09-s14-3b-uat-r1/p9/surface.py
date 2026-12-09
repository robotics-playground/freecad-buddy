import asyncio, json, sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
async def main():
    async with streamablehttp_client("http://127.0.0.1:8765/mcp") as (r,w,_):
        async with ClientSession(r,w) as s:
            await s.initialize()
            t=(await s.list_tools()).tools
            d={x.name:{"addProps":x.inputSchema.get("additionalProperties"),"props":list(x.inputSchema.get("properties",{}))} for x in t}
            out=sys.argv[1]
            json.dump(d,open(out,"w"),indent=1)
            print(len(t))
asyncio.run(main())
