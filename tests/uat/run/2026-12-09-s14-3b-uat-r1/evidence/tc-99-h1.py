import asyncio, sys
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
RUN="/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence"
ADDON="/home/cua/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy"
async def go(cwd, mutate):
    p = StdioServerParameters(command="docker", args=["exec","-i","-u","cua","-w",cwd,"-e",f"PYTHONPATH={ADDON}","fcb-desktop","fcb-py","-m","freecad_buddy.hosts.main","serve","--mode","inline","--transport","stdio"])
    async with stdio_client(p) as (r,w):
        async with ClientSession(r,w) as s:
            await s.initialize()
            c = await s.call_tool("document_create", {"label":"h1scratch"})
            h = c.structuredContent["structured_content"]["doc"]
            await s.call_tool("script_exec", {"doc":h,"code":"b=doc.addObject('Part::Box','B')\ndoc.recompute()\nresult=1"})
            if mutate:
                m = await s.call_tool("feature_body_create", {"doc":h,"name":"Body"})
                print(cwd, "mutation", m.structuredContent.get("status"))
            else:
                x = await s.call_tool("query_screenshot", {"doc":h})
                print(cwd, "screenshot", x.structuredContent.get("status"))
which=sys.argv[1]
if which=="04": asyncio.run(go(f"{RUN}/tc-99-04-A", False))
else:
    asyncio.run(go(f"{RUN}/tc-99-06-A", True)); asyncio.run(go(f"{RUN}/tc-99-06-B", True))
