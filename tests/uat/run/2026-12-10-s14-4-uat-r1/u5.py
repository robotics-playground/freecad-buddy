import asyncio,sys,json,time
sys.path.insert(0,'.')
from _mcp import *
async def main():
    async with session() as s:
        d=await new_doc(s,"u5")
        t=time.time()
        try:
            res=await asyncio.wait_for(s.call_tool("script_exec",{"doc":d,"code":"import time\ntime.sleep(150)","timeout_s":200}),180)
            print("RETURNED",round(time.time()-t,2),json.dumps(res.structuredContent or [c.text for c in res.content])[:800],flush=True)
        except Exception as ex: print("EXC",round(time.time()-t,2),repr(ex)[:500],flush=True)
asyncio.run(main())
