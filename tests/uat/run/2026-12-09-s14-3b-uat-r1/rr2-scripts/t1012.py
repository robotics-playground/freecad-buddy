import asyncio, json, time, sys
from mcp.client.streamable_http import streamablehttp_client
from mcp import ClientSession
DOC=sys.argv[1]
async def main():
    t0=time.time()
    try:
        async with streamablehttp_client("http://127.0.0.1:18765/mcp") as (r,w,_):
            async with ClientSession(r,w) as s:
                await s.initialize()
                print("CALL_START", flush=True)
                res=await asyncio.wait_for(s.call_tool("script_exec",{"doc":DOC,"code":"import time\ntime.sleep(150)\nresult=1"}),timeout=180)
                txt=[getattr(c,"text",None) for c in res.content]
                print("RETURNED after %.1fs isError=%s"%(time.time()-t0,res.isError), json.dumps(txt)[:1500], flush=True)
    except Exception as e:
        print("EXC after %.1fs"%(time.time()-t0), repr(e)[:600], flush=True)
asyncio.run(main())
