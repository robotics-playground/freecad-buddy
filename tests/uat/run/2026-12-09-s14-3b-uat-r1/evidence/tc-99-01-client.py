import asyncio, json, sys
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
URL = "http://127.0.0.1:18765/mcp"

async def session(headers, label, mutate=False):
    try:
        async with streamablehttp_client(URL, headers=headers, timeout=30) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                tl = await s.list_tools()
                print(label, "initialize OK; tools/list count =", len(tl.tools), "first:", [t.name for t in tl.tools][:3])
                if mutate:
                    c = await s.call_tool("document_create", {"label": "tc99-unauth"})
                    h = c.structuredContent["structured_content"]["doc"]
                    before = await s.call_tool("script_exec", {"doc": h, "code": "from freecad_buddy.usecases.fingerprint import fingerprint\nresult = fingerprint(doc, fresh=True)['digest']", "recompute": False})
                    m = await s.call_tool("feature_body_create", {"doc": h, "name": "UnauthBody"})
                    after = await s.call_tool("script_exec", {"doc": h, "code": "from freecad_buddy.usecases.fingerprint import fingerprint\nresult = fingerprint(doc, fresh=True)['digest']", "recompute": False})
                    print(label, "mutation status:", m.structuredContent.get("status"), "isError", m.isError)
                    print(label, "fingerprint before", before.structuredContent["structured_content"]["value_repr"], "after", after.structuredContent["structured_content"]["value_repr"])
                    await s.call_tool("document_close", {"doc": h})
    except Exception as e:
        print(label, "FAILED:", type(e).__name__, str(e)[:300])

async def main():
    await session({}, "NOAUTH", mutate=True)
    await session({"Authorization": "Bearer garbage-token"}, "WRONGBEARER")
asyncio.run(main())
