import asyncio,glob,json,os,shutil,subprocess,time
from h1lib import *
F=EV+"tc-11-14-docs"
shutil.rmtree(F,ignore_errors=True); os.makedirs(F)
shutil.copy("/repo/benchmarks/g0/golden-models/box-10-20-30.FCStd",F+"/box.FCStd")
os.utime(F+"/box.FCStd",(1700000000,1700000000))
def lst(): 
    return {n:int(os.stat(F+"/"+n).st_mtime) for n in sorted(os.listdir(F))}
def st(r): return r.get("status") or ("schema:"+str(r)[:120])
async def main():
    l1=lst(); print("first",l1)
    async with h1(env_with(set={"FREECAD_BUDDY_WORKDIR":EV+"tc-11-14-wd"}),EV+"tc-11-14-h1.stderr.log") as s:
        h=(await call(s,"document_open",{"path":F+"/box.FCStd"}))["structured_content"]["doc"]
        res={}
        res["tree"]=st(await call(s,"query_tree_summary",{"doc":h}))
        res["obj"]=st(await call(s,"query_object",{"doc":h,"object":"Box"}))
        res["mass"]=st(await call(s,"query_mass_properties",{"doc":h}))
        res["place"]=st(await call(s,"query_placement",{"doc":h,"object":"Box"}))
        res["deps"]=st(await call(s,"query_dependencies",{"doc":h}))
        res["params"]=st(await call(s,"query_parameters",{"doc":h}))
        res["caps"]=st(await call(s,"query_capabilities",{}))
        res["section"]=st(await call(s,"query_section",{"doc":h,"object":"Box","plane":{"normal":"z","offset":{"value":5,"unit":"mm"}}}))
        res["shot"]=st(await call(s,"query_screenshot",{"doc":h}))
        res["vshape"]=st(await call(s,"verify_shape",{"doc":h,"object":"Box"}))
        res["vrec"]=st(await call(s,"verify_recompute",{"doc":h}))
        res["preview"]=st(await call(s,"preview_dry_run",{"doc":h,"operation":{"tool":"feature_part_primitive","args":{"kind":"box","name":"A","length":{"value":5,"unit":"mm"},"width":{"value":5,"unit":"mm"},"height":{"value":5,"unit":"mm"}}}}))
        print(res)
        l2=lst(); print("post-sweep",l2, "names same",list(l1)==list(l2),"mtimes same",l1==l2)
        ex=await call(s,"export_stl",{"doc":h,"path":F+"/tc11-export.stl"}); print("export",st(ex))
        sv=await call(s,"document_save",{"doc":h}); print("save",st(sv))
    l3=lst(); print("third",l3)
    print("new names vs post-sweep",[n for n in l3 if n not in l2],"mtime changed",[n for n in l2 if n in l3 and l3[n]!=l2[n]])
    print("tmp/snap/prev/audit names:",[n for n in l3 if "FCB_TMP" in n or "audit" in n])
asyncio.run(main())
