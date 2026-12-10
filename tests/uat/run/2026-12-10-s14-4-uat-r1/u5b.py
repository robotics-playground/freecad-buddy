import asyncio,sys,json
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        tl=await s.list_tools(); print("tools",len(tl.tools))
        e,_=await timed(s,"document_open",{"path":"/repo/benchmarks/g0/golden-models/box-10-20-30.FCStd"},"open"); print(json.dumps(e)[:400])
asyncio.run(main())
