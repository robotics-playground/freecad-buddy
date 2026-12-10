import asyncio,sys,json
sys.path.insert(0,'.')
from _mcp import *
async def main():
    d=open('doc_tc1209m').read()
    async with session() as s:
        for n,a in (("query_tree_summary",{"doc":d}),("document_list",{})):
            e,t=await timed(s,n,a,"u2"); print(json.dumps(e)[:600]); print("ELAPSED",t)
asyncio.run(main())
