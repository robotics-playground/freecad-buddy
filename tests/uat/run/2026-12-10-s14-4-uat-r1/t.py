import asyncio,sys,json
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        e,_=await timed(s,"document_list",{},"l"); print(e)
asyncio.run(main())
