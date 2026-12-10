import asyncio,sys,json
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        for n in ("document_list","query_capabilities"):
            e,t=await timed(s,n,{},"after"); print(e.get('status'))
asyncio.run(main())
