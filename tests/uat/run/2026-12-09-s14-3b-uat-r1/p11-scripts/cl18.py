import asyncio,shutil,os
from pc import P
async def main():
    base="/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/workdir/tmp/FCB_TMP_session_66621_8209eb0e/"
    for d in ("FCB_TMP_snap_27cuiyoj","FCB_TMP_prev_74eexbok"): shutil.rmtree(base+d,ignore_errors=True)
    async with P() as p:
        l=await p.call("document_list",{}); h=[d["doc"] for d in l["structured_content"]["documents"] if d["label"]=="tc11-18"][0]
        print((await p.call("document_close",{"doc":h})).get("status"))
        print([d["label"] for d in (await p.call("document_list",{}))["structured_content"]["documents"]])
asyncio.run(main())
