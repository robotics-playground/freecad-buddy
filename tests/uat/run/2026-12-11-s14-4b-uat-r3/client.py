import json, subprocess, sys, time, os, threading
RUN="/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-11-s14-4b-uat-r3"
CRUN="/repo/tests/uat/run/2026-12-11-s14-4b-uat-r3"
env=dict(os.environ, PROJECT_ROOT="/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy", RUN_DIR=RUN, FREECAD_BUDDY_AUDIT_LOG=CRUN+"/evidence/tc-10-07-audit.jsonl")
err=open(RUN+"/evidence/tc-10-07-server.stderr.log","w")
p=subprocess.Popen(["bash","/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/scripts/automation/fcb_py.sh","-m","freecad_buddy.hosts.main","serve","--transport","stdio","--mode","inline"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=err,env=env,text=True,bufsize=1)
log=open(RUN+"/evidence/tc-10-10-client.log","w")
def L(*a):
    s=" ".join(str(x) for x in a); log.write(s+"\n"); log.flush(); print(s,flush=True)
nid=[0]
def send(m): p.stdin.write(json.dumps(m)+"\n"); p.stdin.flush()
def rpc(method,params=None):
    nid[0]+=1; send({"jsonrpc":"2.0","id":nid[0],"method":method,"params":params or {}})
    while True:
        line=p.stdout.readline()
        if not line: raise SystemExit("eof")
        m=json.loads(line)
        if m.get("id")==nid[0]: return m
def tool(name,args):
    t=time.monotonic(); r=rpc("tools/call",{"name":name,"arguments":args}); dt=time.monotonic()-t
    res=r.get("result",r)
    sc=res.get("structuredContent") or {}
    txt=res.get("content",[{}])[0].get("text","")
    L(f"--- {name} elapsed={dt:.1f}s"); L(json.dumps(res)[:3000]); return res,dt
r=rpc("initialize",{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"uat","version":"1"}}); send({"jsonrpc":"2.0","method":"notifications/initialized"})
tl=rpc("tools/list"); names=[t["name"] for t in tl["result"]["tools"]]; L("script_exec in tools:", "script_exec" in names)
L("front pid", p.pid)
def env_of(res):
    sc=res.get("structuredContent")
    if sc: return sc
    for c in res.get("content",[]):
        try: return json.loads(c["text"])
        except Exception: pass
    return res
o,_=tool("document_open",{"path":"/repo/benchmarks/g0/golden-models/box-10-20-30.FCStd"})
e=env_of(o); L("open env status", e.get("status")); F=e["structured_content"]["doc"]; L("F",F)
tool("query_tree_summary",{"doc":F})
fp=lambda: tool("preview_dry_run",{"doc":F,"operation":{"tool":"feature_body_create","args":{"name":"FpProbe"}}})
a,_=fp()
code="import time, Part\nend = time.monotonic() + 40\nwhile time.monotonic() < end:\n    Part.makeBox(10, 10, 10).fuse(Part.makeSphere(6))\nb = doc.addObject('Part::Box', 'LateBox'); b.Length = b.Width = b.Height = 5; b.Placement.Base.y = 25; doc.recompute()\nresult = 'done'"
L("MUTATION START", time.strftime("%X"))
m,dt=tool("script_exec",{"doc":F,"code":code,"timeout_s":30})
open(RUN+"/worker_wait","w").write("go")
L("waiting until about 55s after start")
time.sleep(max(0,55-dt)) 
q,_=tool("query_tree_summary",{"doc":F})
b,_=fp()
s,_=tool("document_save",{"doc":F,"path":CRUN+"/evidence/tc-10-10-F.FCStd"})
L("SAVED; waiting for flag")
while not os.path.exists(RUN+"/retry_go"): time.sleep(1)
m2,_=tool("script_exec",{"doc":F,"code":"result='noop retry'","timeout_s":30})
q2,_=tool("query_tree_summary",{"doc":F})
L("DONE"); 
while not os.path.exists(RUN+"/stop"): time.sleep(1)
p.stdin.close(); time.sleep(2); p.terminate()
