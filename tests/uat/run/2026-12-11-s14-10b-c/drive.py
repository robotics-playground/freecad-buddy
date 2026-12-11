"""Failure-path timing driver (host uv env, container MCP at 127.0.0.1:18765).

usage: drive.py <container document path> <out.json> [instrument [base]]
Opens the document, optionally installs instrument.py through script_exec, changes
sensor_parameters.right_fin_round_radius by +0.2 mm, then polls document_list every 10 s until
FreeCAD answers again. Prints and writes each call's wall time and status.
"""

import asyncio
import json
import sys
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"
VARSET = "sensor_parameters"
PARAM = "right_fin_round_radius"
INSTRUMENT = "/repo/tests/uat/run/2026-12-11-s14-10b-c/instrument.py"


async def call(session, log, tool, args):
    started = time.monotonic()
    res = await session.call_tool(tool, args)
    seconds = round(time.monotonic() - started, 2)
    envelope = res.structuredContent or {}
    content = envelope.get("structured_content") or {}
    row = {
        "tool": tool,
        "seconds": seconds,
        "status": envelope.get("status"),
        "detail": json.dumps(envelope.get("detail"))[:300],
        "wall": time.strftime("%H:%M:%S"),
    }
    mutation = content.get("mutation") or {}
    if mutation:
        row["rollback_proven"] = mutation.get("rollback_proven")
        row["explanation"] = str((mutation.get("post_verify") or {}).get("explanation"))[:300]
    log.append(row)
    print(json.dumps(row), flush=True)
    return envelope, content


async def main(path, out, instrument, base):
    log = []
    async with streamablehttp_client(URL, timeout=900, sse_read_timeout=900) as (r, w, _):
        async with ClientSession(r, w) as session:
            await session.initialize()
            _, opened = await call(session, log, "document_open", {"path": path})
            doc = opened["doc"]
            if instrument:
                await call(
                    session,
                    log,
                    "script_exec",
                    {"doc": doc, "recompute": False, "code": f"BASE_EMULATION = {base}\nexec(open({INSTRUMENT!r}).read())"},
                )
            _, varset = await call(session, log, "query_object", {"doc": doc, "object": VARSET})
            base = varset["properties"][PARAM]
            value = base["value"] if isinstance(base, dict) else float(str(base).split()[0])
            started = time.monotonic()
            await call(
                session,
                log,
                "feature_set_parameters",
                {"doc": doc, "feature": VARSET, "parameters": {PARAM: {"value": value + 0.2, "unit": "mm"}}},
            )
            while True:
                envelope, _ = await call(session, log, "document_list", {})
                if envelope.get("status") == "OK":
                    break
                await asyncio.sleep(10)
            log.append({"answered_after_s": round(time.monotonic() - started, 2)})
            await call(session, log, "document_close", {"doc": doc})
    with open(out, "w") as handle:
        json.dump(log, handle, indent=1)


asyncio.run(main(sys.argv[1], sys.argv[2], len(sys.argv) > 3 and sys.argv[3] == "instrument", "base" in sys.argv[4:]))
