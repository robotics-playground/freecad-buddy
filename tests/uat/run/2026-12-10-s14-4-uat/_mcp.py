"""Shared helpers: one MCP session against the container proxy, timed calls, envelope print."""
import asyncio, json, time
from contextlib import asynccontextmanager
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"

@asynccontextmanager
async def session():
    async with streamablehttp_client(URL, timeout=30, sse_read_timeout=900) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            yield s

async def timed(s, name, args, label):
    t = time.time()
    res = await s.call_tool(name, args)
    env = res.structuredContent or {}
    if "status" not in env and res.content:
        text = res.content[0].text
        try:
            env = json.loads(text)
        except ValueError:
            env = {"status": text.split(":")[0], "detail": text}
    took = round(time.time() - t, 2)
    detail = env.get("detail")
    print(f"[{label}] {name} {took}s status={env.get('status')} detail={json.dumps(detail)[:420]}", flush=True)
    return env, took

async def new_doc(s, label):
    env, _ = await timed(s, "document_create", {"label": label}, "create")
    return env["structured_content"]["doc"]
