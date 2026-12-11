import asyncio,hashlib,json,os,threading,subprocess
from h1lib import *
P=EV+"tc-11-15-append.jsonl"
if os.path.exists(P): os.remove(P)
BOX=lambda n:{"kind":"box","name":n,"length":{"value":10,"unit":"mm"},"width":{"value":10,"unit":"mm"},"height":{"value":10,"unit":"mm"}}
async def batch(tag,n):
    async with h1(env_with(set={"FREECAD_BUDDY_AUDIT_LOG":P}),EV+f"tc-11-15-{tag}.stderr.log") as s:
        h=(await call(s,"document_create",{"label":"tc11-15"}))["structured_content"]["doc"]
        for i in range(n): r=await call(s,"feature_part_primitive",{"doc":h,**BOX(f"{tag}{i}")}); assert r["status"]=="OK",r
async def main():
    await batch("a",3)
    b=open(P,"rb").read(); n1=b.count(b"\n"); d1=hashlib.sha256(b).hexdigest(); print("first batch lines",n1,d1[:12])
    await asyncio.gather(batch("b",3),batch("c",3))
    c=open(P,"rb").read(); lines=c.splitlines(); print("after lines",len(lines),"grew",len(lines)>n1)
    print("prefix identical",c[:len(b)]==b,"digest",hashlib.sha256(c[:len(b)]).hexdigest()==d1)
    bad=0
    for l in lines:
        try: json.loads(l)
        except Exception: bad+=1
    print("unparseable lines",bad)
asyncio.run(main())
