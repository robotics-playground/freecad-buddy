import asyncio, json, os, subprocess, sys
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
RUN="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1"
ADDON=subprocess.run(["fcb-freecad","userdir"],capture_output=True,text=True).stdout.strip()+"/Mod/FreeCADBuddy"
def res(r):
    if r.structuredContent is not None: return r.structuredContent
    return {"text":"".join(b.text for b in r.content if b.type=="text"),"is_error":r.isError}
async def session(name, env_extra, body):
    env=dict(os.environ)
    for k in list(env):
        if k.startswith("FREECAD_BUDDY_"): del env[k]
    env.update(env_extra); env["PYTHONPATH"]=ADDON
    env.setdefault("FREECAD_BUDDY_WORKDIR",RUN+"/p9/workdir-"+name)
    params=StdioServerParameters(command="fcb-py",args=["-m","freecad_buddy.hosts.main","serve","--mode","inline","--transport","stdio"],env=env)
    errf=open(RUN+f"/evidence/tc-09-{name}-server.stderr.log","w")
    async with stdio_client(params,errlog=errf) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            async def call(t,**a): return res(await s.call_tool(t,a))
            async def tools(): return [t.name for t in (await s.list_tools()).tools]
            call.tools=tools
            await body(call)
    errf.close()
