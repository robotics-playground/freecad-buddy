"""Time a read while FreeCAD's modal Preferences dialog is up; nothing touches the GUI meanwhile."""
import asyncio, json, time
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client("http://127.0.0.1:18765/mcp", timeout=30, sse_read_timeout=400) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            c = await s.call_tool("document_create", {"label": "modalprobe"})
            doc = c.structuredContent["structured_content"]["doc"] if "structured_content" in (c.structuredContent or {}) else c.structuredContent["doc"]
            code = ("from PySide import QtCore\nimport FreeCADGui\n"
                    "QtCore.QTimer.singleShot(0, lambda: FreeCADGui.runCommand('Std_DlgPreferences'))\nresult = 'scheduled'")
            t = time.time(); r1 = await s.call_tool("script_exec", {"doc": doc, "code": code})
            print("schedule", round(time.time() - t, 2), r1.isError, flush=True)
            await asyncio.sleep(3)
            t = time.time()
            try:
                r2 = await asyncio.wait_for(s.call_tool("query_tree_summary", {"doc": doc}), 300)
                print("tree", round(time.time() - t, 2), "isError", r2.isError, (r2.content[0].text if r2.content else "")[:160].replace("\n", " | "), flush=True)
            except Exception as e:
                print("tree exception", round(time.time() - t, 2), repr(e), flush=True)
            print("doc", doc, flush=True)

asyncio.run(main())
