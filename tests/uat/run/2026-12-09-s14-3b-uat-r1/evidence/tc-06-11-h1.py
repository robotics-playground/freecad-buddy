import asyncio, json, sys
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

ADDON = "/home/cua/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy"
OUT = "/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence"
params = StdioServerParameters(command="docker", args=["exec","-i","-u","cua","-e",f"PYTHONPATH={ADDON}","-e",f"FREECAD_BUDDY_AUDIT_LOG={OUT}/tc-06-11-audit.jsonl","-e","FREECAD_BUDDY_WORKDIR=/tmp/tc0611-h1","fcb-desktop","fcb-py","-m","freecad_buddy.hosts.main","serve","--mode","inline","--transport","stdio"])

async def main():
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            cap = await s.call_tool("query_capabilities", {})
            print("CAPS", json.dumps(cap.structuredContent)[:600])
            d = await s.call_tool("document_open", {"path": "/repo/benchmarks/g0/golden-models/box-10-20-30.FCStd"})
            h = d.structuredContent["structured_content"]["doc"] if "structured_content" in d.structuredContent else d.structuredContent["doc"]
            shot = await s.call_tool("query_screenshot", {"doc": h, "view": {"camera": "iso"}})
            print("SHOT", json.dumps(shot.structuredContent))
            print("ISERR", shot.isError)
asyncio.run(main())
