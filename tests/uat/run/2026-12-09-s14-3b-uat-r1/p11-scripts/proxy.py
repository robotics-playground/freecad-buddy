import asyncio,json,sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from h1lib import env_obj
async def main():
    async with streamablehttp_client("http://127.0.0.1:8765/mcp") as (r,w,_):
        async with ClientSession(r,w) as s:
            await s.initialize()
            ts=(await s.list_tools()).tools
            print("count",len(ts),"exec",any(t.name=="script_exec" for t in ts))
            for spec in sys.argv[1:]:
                n,a=spec.split("=",1)
                x=await s.call_tool(n,json.loads(a)); print(n,json.dumps(env_obj(x),default=str)[:1500])
asyncio.run(main())
