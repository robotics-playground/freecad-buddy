import asyncio,sys,json,time
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        e,_=await timed(s,"document_close",{"doc":open('doc_tc1209m').read()},"close-tc1209m"); print(json.dumps(e)[:300])
        d=await new_doc(s,"u4")
        for label,args in (("a",{"doc":d,"code":"import time\ntime.sleep(45)\nresult='slept 45'"}),("b",{"doc":d,"code":"result=1","timeout_s":601}),("c",{"doc":d,"code":"result=1","timeout_s":0}),("d",{"doc":d,"code":"result=1","timeout_s":600})):
            t=time.time(); res=await s.call_tool("script_exec",args); took=round(time.time()-t,2)
            print("=====",label,"ELAPSED",took); print(json.dumps(res.structuredContent or [c.text for c in res.content],indent=1)[:1500],flush=True)
        e,_=await timed(s,"document_close",{"doc":d},"close-u4"); print(json.dumps(e)[:300])
asyncio.run(main())
