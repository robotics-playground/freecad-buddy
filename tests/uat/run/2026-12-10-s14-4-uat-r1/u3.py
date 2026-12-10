import asyncio,sys,json,time
sys.path.insert(0,'.')
from _mcp import *
async def main():
    d=open('doc_tc1209m').read()
    async with session() as s:
        code="from PySide import QtCore\nimport FreeCADGui\nQtCore.QTimer.singleShot(0, lambda: FreeCADGui.runCommand('Std_DlgPreferences'))\nresult='scheduled'"
        r=[]
        for label,n,a,pre in (("a-script","script_exec",{"doc":d,"code":code},0),("c-tree","query_tree_summary",{"doc":d},3),("c2-list","document_list",{},0),("d-list","document_list",{},0)):
            await asyncio.sleep(pre)
            t=time.time()
            res=await s.call_tool(n,a)
            took=round(time.time()-t,2)
            print("=====",label,n,"ELAPSED",took,flush=True)
            print("structured:",json.dumps(res.structuredContent,indent=1),flush=True)
            print("content:",[getattr(c,'text',None) for c in res.content],flush=True)
asyncio.run(main())
