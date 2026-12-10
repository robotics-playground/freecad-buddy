import asyncio,sys,json
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        e,_=await timed(s,"view_fit_viewport",{"doc":"fcb-doc:rCACUZhVaB7JJm63WUg7uw"},"fit"); print(json.dumps(e)[:400])
asyncio.run(main())
