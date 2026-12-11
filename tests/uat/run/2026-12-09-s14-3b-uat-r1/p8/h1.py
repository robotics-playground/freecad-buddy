import asyncio, json, os, subprocess, sys
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
RUN="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1"
rect=json.load(open(RUN+"/p8/rect.json"))
ADDON=subprocess.run(["fcb-freecad","userdir"],capture_output=True,text=True).stdout.strip()+"/Mod/FreeCADBuddy"
PAD30={"body":"Body","profile":"Sketch","name":"Pad","length":{"value":30,"unit":"mm"}}
def res(r):
    if r.structuredContent is not None: return r.structuredContent
    return {"text":"".join(b.text for b in r.content if b.type=="text"),"is_error":r.isError}
def sc(r): return r.get("structured_content",r)
async def session(name, env_extra, unset, body, audit=None):
    env=dict(os.environ); 
    for k in list(env):
        if k.startswith("FREECAD_BUDDY_"): del env[k]
    env.update(env_extra); env["PYTHONPATH"]=ADDON
    if audit: env["FREECAD_BUDDY_AUDIT_LOG"]=audit
    env["FREECAD_BUDDY_WORKDIR"]=RUN+"/p8/workdir-"+name
    params=StdioServerParameters(command="fcb-py",args=["-m","freecad_buddy.hosts.main","serve","--mode","inline","--transport","stdio"],env=env)
    errf=open(RUN+f"/p8/h1-{name}.stderr","w")
    async with stdio_client(params,errlog=errf) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            async def call(t,**a): return res(await s.call_tool(t,a))
            await body(call)
    errf.close()
def m(r): return (r.get("text") or "")[:160]+" | "+str((r.get("detail") or {}).get("message") if isinstance(r.get("detail"),dict) else r.get("detail"))[:200]+" | st="+str(r.get("status"))
async def build(call,label):
    d=sc(await call("document_create",label=label))["doc"]
    for t,a in [("feature_body_create",{"name":"Body"}),("sketch_create",{"name":"Sketch","body":"Body","plane":"XY"}),("sketch_add_geometry",{"sketch":"Sketch",**rect})]:
        r=await call(t,doc=d,**a)
    return d
async def run05(call):
    d=await build(call,"H105")
    r=await call("feature_pad",doc=d,**PAD30); print("05 pad auto",r.get("status"))
    op={"tool":"feature_set_parameters","args":{"feature":"Pad","parameters":{"Length":{"value":40,"unit":"mm"}}}}
    a=await call("preview_dry_run",doc=d,operation=op,render="auto"); print("05 H1 auto",a.get("status"),sc(a)["diff"]["render"])
    b=await call("preview_dry_run",doc=d,operation=op,render="off"); print("05 H1 off",b.get("status"),sc(b)["diff"]["render"])
async def run18(label,gated_env,unset):
    async def body(call):
        d=sc(await call("document_create",label="H118"))["doc"]
        r=await call("feature_body_create",doc=d,name="Body"); print(label,"no-confirm",m(r))
        if label=="unset":
            f=await call("feature_body_create",doc=d,name="Body2",confirm={"preview_id":"fcb-preview:forged.AAAA"}); print(label,"forged",m(f))
    audit=RUN+f"/p8/tc-08-18-approve-{label}.jsonl"
    if os.path.exists(audit): os.remove(audit)
    await session("18"+label,gated_env,unset,body,audit)
which=sys.argv[1]
if which=="05": asyncio.run(session("05",{}, True, run05))
else:
    for label,env in [("unset",{}),("1",{"FREECAD_BUDDY_AUTO_APPROVE":"1"}),("0",{"FREECAD_BUDDY_AUTO_APPROVE":"0"}),("true",{"FREECAD_BUDDY_AUTO_APPROVE":"true"})]:
        asyncio.run(run18(label,env,label=="unset"))
