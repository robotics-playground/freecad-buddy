import asyncio,json,os,sys,glob,shutil,socket,subprocess,time
from pc import P
from rawp10 import disc,hello,readline
H=sys.argv[1]; EV="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/"; U="/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/"
d=disc(); tok=d["token"]; print("token masked",tok[:4],len(tok))
async def main():
    out=[]
    async with P() as p:
        BOX={"kind":"box","name":"Tok16","length":{"value":5,"unit":"mm"},"width":{"value":5,"unit":"mm"},"height":{"value":5,"unit":"mm"}}
        for n,a in (("query_tree_summary",{"doc":H}),("query_object",{"doc":H,"object":"Box"}),("verify_shape",{"doc":H,"object":"Box"}),("export_step",{"doc":H,"path":EV+"tc-11-16-x.step"}),("query_screenshot",{"doc":H}),("feature_part_primitive",{"doc":H,**BOX}),("query_capabilities",{})):
            r=await p.call(n,a); out.append({"tool":n,"envelope":r})
        caps=out[-1]["envelope"]["structured_content"]
    json.dump(out,open(EV+"tc-11-16-e2e-report.json","w"),default=str)
    shot=[o for o in out if o["tool"]=="query_screenshot"][0]["envelope"]
    print("shot keys",list(shot.keys()), json.dumps(shot)[:300])
    # undo the mutation: delete object
    async with P() as p:
        print("cleanup",(await p.call("document_object_delete",{"doc":H,"object":"Tok16"})).get("status"))
    print("tok in envelopes",tok in open(EV+"tc-11-16-e2e-report.json").read())
    print("tok in caps values",tok in json.dumps(caps))
    # png
    import re
    m=re.search(r'(/[^"\\]+\.png)',json.dumps(shot))
    if m:
        pth=m.group(1); print("png",pth,os.path.exists(pth))
        if os.path.exists(pth): shutil.copy(pth,EV+"tc-11-16-shot.png"); print("tok in png",tok.encode() in open(EV+"tc-11-16-shot.png","rb").read())
    for f in ("audit.jsonl","addon.log","mcp-proxy.log"):
        print("tok in",f,tok in open(U+f,errors="ignore").read())
    shutil.copy(U+"audit.jsonl",EV+"tc-11-16-audit.jsonl") if False else None
    subprocess.run("pkill -f 'hosts.main serve --mode rpc'",shell=True); time.sleep(2)
    s=socket.create_connection(("127.0.0.1",d["port"]),timeout=5); s.sendall(hello(tok,d)); r=json.loads(readline(s)); print("hello keys",sorted(r["result"].keys()),"tok in reply",tok in json.dumps(r))
asyncio.run(main())
