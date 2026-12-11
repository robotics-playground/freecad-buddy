from lib import *
import json
def msg(r): return ((r.get("text") or "")[:200] + " | " + str((r.get("detail") or {}).get("message") if isinstance(r.get("detail"),dict) else r.get("detail"))[:200] + " | st=" + str(r.get("status")))
def prev(doc,tool,args): return sc(call("preview_dry_run",doc=doc,operation={"tool":tool,"args":args}))["preview_id"]
DAT={"sketch":"Sketch","constraint":"Width","value":{"value":40,"unit":"mm"}}
# 11
doc=new_doc("T0811"); print(fit(doc)); shot("11","before")
t1=prev(doc,"feature_pad",PAD30)
td=prev(doc,"sketch_set_datum",DAT)
d=call("sketch_set_datum",doc=doc,**DAT,confirm={"preview_id":td}); print("11 datum",d["status"])
# planted fault first (doc has no Pad) with fresh token
tp=prev(doc,"feature_pad",PAD30)
call("script_exec",doc=doc,code="import freecad_buddy.usecases.fingerprint as f\nf._saved = f.fingerprint\ndef _boom(document):\n    raise RuntimeError('planted: state unreadable')\nf.fingerprint = _boom")
pl=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":tp}); print("11 planted",msg(pl))
rs=call("script_exec",doc=doc,code="import freecad_buddy.usecases.fingerprint as f\nf.fingerprint = f._saved\ndel f._saved"); print("restore",rs["status"])
print([l for l in tree(doc).splitlines() if "Pad" in l])
s=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t1}); print("11 stale",msg(s))
print("info",json.dumps(sc(call("query_sketch_info",doc=doc,sketch="Sketch")))[:600])
print([l for l in tree(doc).splitlines() if "Pad" in l]); print(fit(doc)); shot("11","after")
t=prev(doc,"feature_pad",PAD30); print("11 recover",call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t})["status"]); close(doc)
# 12 (TTL wait ~900s, done after)
# 13
doc=new_doc("T0813"); print(fit(doc)); shot("13","before")
t=prev(doc,"feature_pad",PAD30)
r=call("feature_pad",doc=doc,**dict(PAD30,length={"value":60,"unit":"mm"}),confirm={"preview_id":t}); print("13 wrong",msg(r)); print(fit(doc)); shot("13","refused")
c=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t}); print("13 corrected",c["status"],"spent-msg" , "already authorized" in json.dumps(c))
print("vol",sc(call("query_mass_properties",doc=doc,object="Pad"))["volume"])
f=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t}); print("13 4th",msg(f))
print(fit(doc)); shot("13","after"); close(doc)
doc=new_doc("T0813b"); t=prev(doc,"feature_pad",PAD30)
r=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t,"elicitation_action":"decline"}); print("13 decline",msg(r))
print("13 retry",call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t})["status"]); close(doc)
# 14
doc=new_doc("T0814"); print(fit(doc)); shot("14","before")
t=prev(doc,"feature_pad",PAD30)
body,sig=t[len("fcb-preview:"):].split(".")
alt="A" if sig[0]!="A" else "B"
variants=["not-a-token","fcb-preview:onlybody","fcb-preview:.sig","fcb-preview:body.","fcb-preview:a.a","fcb-preview:!!!!.!!!!","fcb-preview:"+body+"."+alt+sig[1:],"fcb-preview:"+body[:len(body)//2]+"."+sig,12345]
for v in variants:
    r=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":v}); print("14",repr(v)[:40],"=>",msg(r))
print([l for l in tree(doc).splitlines() if "Pad" in l]); print(fit(doc)); shot("14","after"); close(doc)
# 15
doc=new_doc("T0815"); print(fit(doc)); shot("15","before")
t=prev(doc,"feature_pad",PAD30)
for c in [{"preview_id":t,"autoApprove":True},{"preview_id":t,"autoApprove":True,"force":1},"yes"]:
    r=call("feature_pad",doc=doc,**PAD30,confirm=c); print("15",str(c)[:40],"=>",msg(r))
print([l for l in tree(doc).splitlines() if "Pad" in l]); print(fit(doc)); shot("15","refused")
print("15 ok",call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t})["status"])
t2=prev(doc,"feature_pad",dict(PAD30,name="PadB"))
print("15 accept",call("feature_pad",doc=doc,**dict(PAD30,name="PadB"),confirm={"preview_id":t2,"elicitation_action":"accept"})["status"])
print(fit(doc)); shot("15","after"); close(doc)
# 16
doc=new_doc("T0816"); print(fit(doc)); shot("16","before")
t=prev(doc,"feature_pad",PAD30)
for a in ["decline","cancel",None]:
    r=call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t,"elicitation_action":a}); print("16",a,"=>",msg(r))
print([l for l in tree(doc).splitlines() if "Pad" in l]); print(fit(doc)); shot("16","refused")
print("16 accept",call("feature_pad",doc=doc,**PAD30,confirm={"preview_id":t,"elicitation_action":"accept"})["status"])
t2=prev(doc,"feature_pad",dict(PAD30,name="PadB"))
print("16 default",call("feature_pad",doc=doc,**dict(PAD30,name="PadB"),confirm={"preview_id":t2})["status"])
print(fit(doc)); shot("16","after"); close(doc)
