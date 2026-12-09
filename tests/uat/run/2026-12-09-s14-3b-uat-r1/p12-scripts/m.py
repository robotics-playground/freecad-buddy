import asyncio, json, sys, time
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
async def main(calls):
    t0=time.time()
    async with streamablehttp_client("http://127.0.0.1:18765/mcp") as (r,w,_):
        async with ClientSession(r,w) as s:
            await s.initialize()
            for tool,args in calls:
                t=time.time()
                try:
                    res=await s.call_tool(tool,args)
                    texts=[c.text for c in res.content if hasattr(c,"text")]
                    out={"tool":tool,"secs":round(time.time()-t,2),"isError":res.isError,"nblocks":len(texts),"chars":[len(x) for x in texts],"text":texts}
                except Exception as e:
                    out={"tool":tool,"secs":round(time.time()-t,2),"exception":repr(e)}
                print(json.dumps(out,ensure_ascii=False)[:int(__import__("os").environ.get("MAXC","1500"))])
# usage: m.py tool 'json' [tool 'json' ...]
a=sys.argv[1:]
asyncio.run(main([(a[i],json.loads(a[i+1])) for i in range(0,len(a),2)]))
