"""Raw MCP caller for the 14.9 UAT: mcpcall.py <tool> '<json args>' [...]; '$DOC' in args is
replaced by the handle the first document_create/document_open returned. Prints the text and
the structured result (cut)."""
import asyncio, json, os, sys, time
LIMIT = int(os.environ.get("MCP_LIMIT", "900"))
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

async def main(pairs):
    doc = None
    async with streamablehttp_client("http://127.0.0.1:18765/mcp", timeout=600, sse_read_timeout=900) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            for tool, args in pairs:
                if doc:
                    args = args.replace("$DOC", doc)
                t0 = time.monotonic()
                res = await s.call_tool(tool, json.loads(args))
                dt = time.monotonic() - t0
                env = res.structuredContent or {}
                sc = env.get("structured_content") or {}
                if tool in ("document_create", "document_open") and "doc" in sc:
                    doc = sc["doc"]
                print(f"### {tool} {args[:110]}  ({dt:.2f} s)")
                print(env.get("status"), json.dumps(env.get("detail"))[:300])
                print(json.dumps(sc)[:LIMIT])

pairs = list(zip(sys.argv[1::2], sys.argv[2::2]))
asyncio.run(main(pairs))
