"""Live Q1/Q4/Q5 check with raw MCP clients against the headless front (H1) or the GUI proxy.

Usage: live_queue.py headless|gui <container_out_dir> <queue_limit_s>
Scenario busy:   A sleeps 3*limit; B (token) waits and is refused bridge.busy started:false at
                 about limit; A (token) ticks "running" every 5 s; C (no token) gets no tick.
Scenario cancel: A sleeps 12 s; B (a canary script) is queued, then cancelled by the client;
                 after A ends, B's canary file does not exist and the session still lists tools.
"""

import asyncio
import json
import sys
import time
from contextlib import asynccontextmanager

from mcp import ClientSession, types
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamablehttp_client

MODE, OUT, LIMIT = sys.argv[1], sys.argv[2], float(sys.argv[3])
T0 = time.monotonic()
DOC = None


def stamp() -> str:
    return f"{time.monotonic() - T0:6.1f}s"


def log(*parts) -> None:
    print(stamp(), *parts, flush=True)


@asynccontextmanager
async def connect():
    if MODE == "headless":
        params = StdioServerParameters(
            command="docker",
            args=[
                "exec", "-i", "-u", "cua",
                "-e", "PYTHONPATH=/home/cua/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy",
                "-e", f"FREECAD_BUDDY_AUDIT_LOG={OUT}/audit-headless.jsonl",
                "-e", f"FREECAD_BUDDY_QUEUE_LIMIT_S={LIMIT}",
                "fcb-desktop", "fcb-py", "-m", "freecad_buddy.hosts.main",
                "serve", "--mode", "inline", "--transport", "stdio",
            ],
        )
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    else:
        async with streamablehttp_client("http://127.0.0.1:18765/mcp") as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


def recorder(name: str):
    async def on_progress(progress, total, message):
        log(f"tick {name}: progress={progress:.1f} message={message!r}")

    return on_progress


def summary(result: types.CallToolResult) -> str:
    data = result.structuredContent or {}
    detail = data.get("detail") or {}
    return json.dumps(
        {
            "status": data.get("status"),
            "code": detail.get("code") if isinstance(detail, dict) else None,
            "started": (detail.get("data") or {}).get("started") if isinstance(detail, dict) else None,
            "message": (detail.get("message") if isinstance(detail, dict) else None),
            "text": None if data else (result.content[0].text[:200] if result.content else None),
        }
    )


async def busy(session: ClientSession) -> None:
    sleep_s = int(3 * LIMIT)
    code = f"import time\ntime.sleep({sleep_s})\nresult = {sleep_s}"
    log(f"A start script_exec sleep {sleep_s} s (token)")
    a = asyncio.ensure_future(
        session.call_tool("script_exec", {"doc": DOC, "code": code, "timeout_s": 120}, progress_callback=recorder("A"))
    )
    await asyncio.sleep(1.5)
    log("B start document_list (token) while A runs")
    b = asyncio.ensure_future(session.call_tool("document_list", {}, progress_callback=recorder("B")))
    log("C start document_list (no token) while A runs")
    c = asyncio.ensure_future(session.call_tool("document_list", {}))
    for name, task in (("B", b), ("C", c), ("A", a)):
        result = await task
        log(f"{name} done:", summary(result))


async def cancel(session: ClientSession) -> None:
    canary = f"{OUT}/canary-{MODE}.txt"
    a_code = "import time\ntime.sleep(12)\nresult = 12"
    b_code = f"open({canary!r}, 'w').write('B ran')\nresult = 'B ran'"
    log("A start script_exec sleep 12 s")
    a = asyncio.ensure_future(session.call_tool("script_exec", {"doc": DOC, "code": a_code, "timeout_s": 60}))
    await asyncio.sleep(1.5)
    b_id = session._request_id  # the id the next request gets
    log(f"B start script_exec canary (request id {b_id}) while A runs")
    request = types.ClientRequest(
        types.CallToolRequest(
            params=types.CallToolRequestParams(name="script_exec", arguments={"doc": DOC, "code": b_code})
        )
    )
    b = asyncio.ensure_future(session.send_request(request, types.CallToolResult))
    await asyncio.sleep(2.0)
    log(f"B cancel (notifications/cancelled requestId={b_id})")
    await session.send_notification(
        types.ClientNotification(
            types.CancelledNotification(
                method="notifications/cancelled",
                params=types.CancelledNotificationParams(requestId=b_id, reason="verifier"),
            )
        )
    )
    try:
        result = await asyncio.wait_for(b, 20)
        log("B answered:", summary(result))
    except Exception as error:  # noqa: BLE001 - record what the client sees
        log(f"B raised: {type(error).__name__}: {error}")
    result = await a
    log("A done:", summary(result))
    await asyncio.sleep(3)
    check = await session.call_tool(
        "script_exec",
        {"doc": DOC, "code": f"import os\nresult = os.path.exists({canary!r})"},
    )
    log("canary exists check:", json.dumps(check.structuredContent or {})[:400])
    tools = await session.list_tools()
    log(f"session alive: tools/list returned {len(tools.tools)} tools")


async def main() -> None:
    async with connect() as session:
        global DOC
        log(f"connected ({MODE}), queue limit {LIMIT} s")
        created = await session.call_tool("document_create", {"label": f"Verify145{MODE}"})
        DOC = created.structuredContent["structured_content"]["doc"]
        log("document_create:", DOC)
        try:
            await busy(session)
            await cancel(session)
        finally:
            closed = await session.call_tool("document_close", {"doc": DOC})
            log("document_close:", summary(closed))


asyncio.run(main())
