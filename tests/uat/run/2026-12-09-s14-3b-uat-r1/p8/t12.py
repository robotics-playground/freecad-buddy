from lib import *
import json, datetime
def msg(r): return ((r.get("text") or "")[:200] + " | " + str((r.get("detail") or {}).get("message") if isinstance(r.get("detail"),dict) else r.get("detail"))[:200] + " | st=" + str(r.get("status")))
def prev(doc,tool,args): return call("preview_dry_run",doc=doc,operation={"tool":tool,"args":args})
doc=new_doc("T0812"); print(fit(doc)); shot("12","before")
t0=datetime.datetime.now(datetime.timezone.utc)
p=prev(doc,"feature_body_create",{"name":"Probe"}); tok=sc(p)["preview_id"]; exp=sc(p)["expires_at"]
print("t0",t0.isoformat(),"expires",exp, (datetime.datetime.fromisoformat(exp)-t0).total_seconds())
a=call("feature_body_create",doc=doc,name="Probe",confirm={"preview_id":tok}); print("apply",a["status"])
time.sleep(1)
b=call("feature_body_create",doc=doc,name="Probe",confirm={"preview_id":tok}); print("12 spent-not-expired",msg(b))
mint=datetime.datetime.fromisoformat(exp)-datetime.timedelta(seconds=900)
wait=(mint+datetime.timedelta(seconds=906)-datetime.datetime.now(datetime.timezone.utc)).total_seconds(); print("wait",wait,flush=True)
time.sleep(max(wait,0))
c=call("feature_body_create",doc=doc,name="Probe",confirm={"preview_id":tok}); print("12 expired",msg(c))
print([l for l in tree(doc,2).splitlines() if "Probe" in l])
p3=prev(doc,"feature_body_create",{"name":"Probe3"})
d=call("feature_body_create",doc=doc,name="Probe3",confirm={"preview_id":sc(p3)["preview_id"]}); print("12 probe3",d["status"])
print(fit(doc)); shot("12","after"); close(doc); print("DONE")
