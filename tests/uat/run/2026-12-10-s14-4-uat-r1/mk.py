import asyncio,sys,json
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        d=await new_doc(s,sys.argv[1]); print(d); open('doc_'+sys.argv[1],'w').write(d)
asyncio.run(main())
