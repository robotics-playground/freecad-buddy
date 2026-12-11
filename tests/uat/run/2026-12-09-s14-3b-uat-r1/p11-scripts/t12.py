import asyncio,glob,json,os
from h1lib import *
from plate import *
W="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/tc-11-12-workdir"
def cnt(): return len(glob.glob(f"{W}/tmp/FCB_TMP_session_*/FCB_TMP_snap_*"))
P_COMMIT='''
import freecad_buddy.usecases.transaction as t
class _CommitRaises:
    def __init__(self, d): object.__setattr__(self, "_d", d)
    def __getattr__(self, n): return getattr(self._d, n)
    def __setattr__(self, n, v): setattr(self._d, n, v)
    def commitTransaction(self): raise RuntimeError("tc-11-12 forced commit failure")
t._fcb_saved = t.run_mutation
def _wrapped(document, *a, **k):
    out, env = t._fcb_saved(_CommitRaises(document), *a, **k)
    return getattr(out, "_d", out), env
t.run_mutation = _wrapped
result="patched"
'''
R_COMMIT='import freecad_buddy.usecases.transaction as t\nt.run_mutation = t._fcb_saved\nresult="restored"'
P_UNPROVEN='''
import freecad_buddy.usecases.transaction as t
t._fcb_saved = t._prove_rollback
def _raise(document, *a, **k): raise t.RollbackNotProven("tc-11-12 forced", document, a[0] if a else None)
t._prove_rollback = _raise
result="patched"
'''
R_UNPROVEN='import freecad_buddy.usecases.transaction as t\nt._prove_rollback = t._fcb_saved\nresult="restored"'
P_UNHASH='''
import freecad_buddy.usecases.transaction as t
t._fcb_saved = t.fingerprint
def _boom(*a, **k): raise RuntimeError("tc-11-12 forced fingerprint failure")
t.fingerprint = _boom
result="patched"
'''
R_UNHASH='import freecad_buddy.usecases.transaction as t\nt.fingerprint = t._fcb_saved\nresult="restored"'
def show(tag,r):
    sc=r.get("structured_content") or {}
    if "schema_error" in r:
        try: r=json.loads(r["schema_error"][0]); sc=r.get("structured_content") or {}
        except Exception: pass
    m=sc.get("mutation") or {}
    print(tag,"status",r.get("status"),"| text",str(r.get("text"))[:110],"| msg",str((r.get("detail") or {}).get("message"))[:160],"| rolled_back",m.get("rolled_back"),"proof",m.get("rollback_proven"),"| snap",m.get("snapshot_path"),"| count",cnt(), "| snap_exists",(os.path.isdir(os.path.dirname(m["snapshot_path"])) if m.get("snapshot_path") else None))
BOXA={"kind":"box","name":"E5","length":{"value":10,"unit":"mm"},"width":{"value":10,"unit":"mm"},"height":{"value":10,"unit":"mm"}}
async def main():
    async with h1(env_with(set={"FREECAD_BUDDY_WORKDIR":W}),EV+"tc-11-12-h1.stderr.log") as s:
        h,st=await plate(s); print("build",st,"baseline",cnt())
        show("B rollback r50",await call(s,"feature_fillet",{"doc":h,**fil(h,50,"F2")}))
        async def patched(tag,p,rr,tool,args):
            r=await call(s,"script_exec",{"doc":h,"code":p,"recompute":False}); print("patch",tag,r.get("status"))
            show(tag,await call(s,tool,{"doc":h,**args}))
            r=await call(s,"script_exec",{"doc":h,"code":rr,"recompute":False}); print("restore",r.get("status"))
        await patched("C commit-raises",P_COMMIT,R_COMMIT,"feature_fillet",fil(h,2,"F3"))
        await patched("D unproven",P_UNPROVEN,R_UNPROVEN,"feature_fillet",fil(h,50,"F4"))
        show("A commit r2",await call(s,"feature_fillet",{"doc":h,**fil(h,2,"F1")}))
        await patched("E unhashable",P_UNHASH,R_UNHASH,"feature_part_primitive",BOXA)
asyncio.run(main())
