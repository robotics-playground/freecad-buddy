import asyncio, json, os, sys, time
from mcp.client.session import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
# usage: h1.py AUDIT_LOG  tool 'json' ...   ("$h" in json -> handle of last document_open)
A = "/home/cua/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy"
async def main(audit, calls):
    env = dict(os.environ, PYTHONPATH=A, FREECAD_BUDDY_AUDIT_LOG=audit)
    p = StdioServerParameters(command="fcb-py", args=["-m", "freecad_buddy.hosts.main", "serve", "--mode", "inline", "--transport", "stdio"], env=env)
    h = None
    async with stdio_client(p) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            for tool, args in calls:
                a = json.loads(json.dumps(args).replace("$h", h or ""))
                if tool == 'sleep':
                    await asyncio.sleep(args['s']); continue
                t = time.time()
                res = await s.call_tool(tool, a, read_timeout_seconds=__import__('datetime').timedelta(seconds=120))
                txt = res.content[0].text if res.content else ""
                sc = res.structuredContent
                print(f"== {tool} {a} secs={time.time()-t:.1f} isError={res.isError}")
                print(json.dumps(sc)[:1500] if sc is not None else "")
                print(txt[:800])
                if tool == "document_open" and sc: h = (sc.get("structured_content") or sc)["doc"]
a = sys.argv[1:]
asyncio.run(main(a[0], [(a[i], json.loads(a[i + 1])) for i in range(1, len(a), 2)]))
