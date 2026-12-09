import asyncio,json
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from h1lib import env_obj
class P:
    async def __aenter__(self):
        self.c=streamablehttp_client("http://127.0.0.1:8765/mcp"); r,w,_=await self.c.__aenter__()
        self.s=ClientSession(r,w); await self.s.__aenter__(); await self.s.initialize(); return self
    async def __aexit__(self,*a):
        await self.s.__aexit__(*a); await self.c.__aexit__(*a)
    async def call(self,n,a):
        r=await self.s.call_tool(n,a); return env_obj(r) if not r.isError else {"schema_error":[c.text for c in r.content]}
