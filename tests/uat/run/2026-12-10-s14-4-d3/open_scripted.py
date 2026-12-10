"""Open the Preferences dialog from a QTimer lambda through script_exec (the D-3 probe's way)."""
import asyncio, sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main():
    async with streamablehttp_client("http://127.0.0.1:18765/mcp", timeout=30, sse_read_timeout=60) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            c = await s.call_tool("document_create", {"label": "d3"})
            doc = c.structuredContent["structured_content"]["doc"]
            code = ("from PySide import QtCore\nimport FreeCADGui\n"
                    "QtCore.QTimer.singleShot(0, lambda: FreeCADGui.runCommand('Std_DlgPreferences'))\nresult='scheduled'")
            r1 = await s.call_tool("script_exec", {"doc": doc, "code": code})
            print("scheduled", r1.isError, flush=True)
asyncio.run(main())
