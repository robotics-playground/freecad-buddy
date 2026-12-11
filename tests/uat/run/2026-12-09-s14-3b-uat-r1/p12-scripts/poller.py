import asyncio,json,time,sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
OUT=sys.argv[1]; DUR=float(sys.argv[2])
async def main():
    f=open(OUT,"w")
    t_end=time.time()+DUR
    while time.time()<t_end:
        t=time.time()
        try:
            async with streamablehttp_client("http://127.0.0.1:18765/mcp") as (r,w,_):
                async with ClientSession(r,w) as s:
                    await s.initialize()
                    while time.time()<t_end:
                        t=time.time()
                        try:
                            res=await asyncio.wait_for(s.call_tool("query_capabilities",{}),timeout=60)
                            st=json.loads(res.content[0].text)["status"]
                            rec={"t":round(t,2),"dur":round(time.time()-t,3),"status":st}
                        except Exception as e:
                            rec={"t":round(t,2),"dur":round(time.time()-t,3),"exc":repr(e)[:120]}
                        f.write(json.dumps(rec)+"\n"); f.flush()
                        await asyncio.sleep(0.5)
        except Exception as e:
            f.write(json.dumps({"t":round(time.time(),2),"session_exc":repr(e)[:150]})+"\n"); f.flush(); await asyncio.sleep(0.5)
asyncio.run(main())
