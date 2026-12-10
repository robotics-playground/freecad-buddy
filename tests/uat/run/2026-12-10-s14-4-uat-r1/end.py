import asyncio,sys,json
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        e,_=await timed(s,"document_close",{"doc":"fcb-doc:rCACUZhVaB7JJm63WUg7uw"},"close"); 
        e,_=await timed(s,"document_list",{},"list"); print(e.get('structured_content'))
asyncio.run(main())
