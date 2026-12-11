import asyncio, json, os, sys, contextlib
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
RUN="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1"
EV=RUN+"/evidence/"
def env_with(set=None, unset=()):
    e=dict(os.environ)
    for k in list(e):
        if k.startswith("FREECAD_BUDDY_SCRIPT_EXEC") or k=="FREECAD_BUDDY_UNATTENDED": e.pop(k)
    for k in unset: e.pop(k,None)
    e.update(set or {})
    return e
def env_obj(r):
    sc=getattr(r,"structuredContent",None)
    if isinstance(sc,dict) and "status" in sc: return sc
    for c in r.content:
        try:
            d=json.loads(c.text)
            if isinstance(d,dict): return d
        except Exception: pass
    return {"raw":[getattr(c,"text",None) for c in r.content],"isError":r.isError}
@contextlib.asynccontextmanager
async def h1(env, stderr_path):
    params=StdioServerParameters(command=sys.executable,args=["-m","freecad_buddy.hosts.main","serve","--transport","stdio","--mode","inline"],env=env)
    with open(stderr_path,"w") as ef:
        async with stdio_client(params, errlog=ef) as (r,w):
            async with ClientSession(r,w) as s:
                await s.initialize()
                yield s
async def call(s,name,args):
    r=await s.call_tool(name,args)
    return env_obj(r) if not r.isError else {"schema_error":[c.text for c in r.content]}
async def tools(s):
    return [t for t in (await s.list_tools()).tools]
