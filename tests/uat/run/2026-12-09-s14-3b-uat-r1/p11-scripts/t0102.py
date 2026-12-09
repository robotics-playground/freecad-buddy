import asyncio,json,sys
from h1lib import *
import subprocess
async def tc01():
    out={}
    async with h1(env_with(set={"FREECAD_BUDDY_AUDIT_LOG":EV+"tc-11-01-audit.jsonl"}),EV+"tc-11-01-h1.stderr.log") as s:
        ts=await tools(s); out["h1_count"]=len(ts); out["h1_has_exec"]=any(t.name=="script_exec" for t in ts)
        out["h1_caps"]=(await call(s,"query_capabilities",{}))["structured_content"].get("exec_enabled")
        d=await call(s,"document_create",{"label":"tc11-01"}); h=d["structured_content"]["doc"]
        e=await call(s,"script_exec",{"doc":h,"code":"result = len(doc.Objects)"})
        out["exec_status"]=e["status"]; out["value_repr"]=e["structured_content"].get("value_repr")
    return out
async def tc02():
    runs={"a":{"FREECAD_BUDDY_SCRIPT_EXEC":"0"},"b":{"FREECAD_BUDDY_SCRIPT_EXEC":"true"},"c":{"FREECAD_BUDDY_UNATTENDED":"1"},
    "d":{"FREECAD_BUDDY_UNATTENDED":"1","FREECAD_BUDDY_SCRIPT_EXEC_UNATTENDED":"1"},"e":{"FREECAD_BUDDY_UNATTENDED":"1","FREECAD_BUDDY_SCRIPT_EXEC_UNATTENDED":"true"},"f":{"FREECAD_BUDDY_UNATTENDED":"yes"}}
    out={}
    for k,v in runs.items():
        p=EV+f"tc-11-02-{k}.stderr.log"
        async with h1(env_with(set=v),p) as s:
            ts=await tools(s); c=(await call(s,"query_capabilities",{}))["structured_content"].get("exec_enabled")
        out[k]={"count":len(ts),"exec":any(t.name=="script_exec" for t in ts),"exec_enabled":c,"warn":"SECURITY: script_exec ENABLED" in open(p).read()}
    return out
async def tc03():
    p=EV+"tc-11-03-audit.jsonl"
    async with h1(env_with(set={"FREECAD_BUDDY_AUDIT_LOG":p}),EV+"tc-11-03-h1.stderr.log") as s:
        d=await call(s,"document_create",{"label":"tc11-03"}); h=d["structured_content"]["doc"]
        e=await call(s,"script_exec",{"doc":h,"code":"result = doc.Name"})
    L=[json.loads(l) for l in open(p)]
    ex=[l for l in L if l.get("tool")=="script_exec"]
    return {"status":e["status"],"n":len(ex),"events":[l["event"] for l in ex],"digests":[l.get("params_digest") for l in ex],
     "code":[l.get("code") for l in ex],"verdicts":["verify_verdict" in l and l["verify_verdict"] for l in ex],"fp":[l.get("fingerprint_before","MISSING") for l in ex],"schema":[l.get("schema") for l in ex],"keys0":sorted(ex[0].keys()) if ex else None}
async def tc04():
    out={}
    async with h1(env_with(),EV+"tc-11-04-h1.stderr.log") as s:
        ts=await tools(s); out["count"]=len(ts); 
        out["all_closed"]=all(t.inputSchema.get("additionalProperties") is False for t in ts)
        out["open_schema"]=[t.name for t in ts if t.inputSchema.get("additionalProperties") is not False]
        d=await call(s,"document_create",{"label":"tc11-04"}); h=d["structured_content"]["doc"]
        a=await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":"script_exec","args":{"code":"result = 1"}}})
        b=await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":"no_such_tool","args":{}}})
        out["prev_exec"]=a
        out["prev_unknown"]=b
        x=await call(s,"document_list",{"bogus":1}); out["extra_arg"]=x
        out["tree"]=(await call(s,"query_tree_summary",{"doc":h,"bogus":1}))
    return out
asyncio.run(globals()["tc"+sys.argv[1]]().__class__ and None) if False else None
r=asyncio.run(globals()["tc"+sys.argv[1]]())
print(json.dumps(r,indent=1,default=str))
