"""CAP-7 whole typed-call timing (decision 50 Q3 / 52), host uv env against the container MCP.

usage: time_cap7.py <container path of the CAP-7 copy> <n per mode> <out.json>
Per mode (unfrozen, then frozen after feature_freeze of the fuse): n fin changes that alternate
right_fin_round_radius between base + 0.2 mm and base. After each call the driver waits until
document_list answers (FreeCAD idle again) and records that settle time apart from the call.
A sample counts only when the call returned OK. One warm-up fin change runs first and is
discarded: the first rebuild of this copy on 26.3 also rebuilds every drifting object. After a
call that is not OK the driver reads the VarSet (query_object), which clears the document-suspect
guard, so the series goes on.
"""

import asyncio
import json
import statistics
import sys
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"
FUSE = "sherpa_core_with_deck"
VARSET = "sensor_parameters"
PARAM = "right_fin_round_radius"
DELTA = 0.2


async def call(session, tool, args):
    started = time.monotonic()
    res = await session.call_tool(tool, args)
    envelope = res.structuredContent or {}
    return time.monotonic() - started, envelope


async def settle(session):
    started = time.monotonic()
    while True:
        _, envelope = await call(session, "document_list", {})
        if envelope.get("status") == "OK":
            return round(time.monotonic() - started, 2)
        await asyncio.sleep(2)


async def change(session, doc, target):
    seconds, envelope = await call(
        session,
        "feature_set_parameters",
        {"doc": doc, "feature": VARSET, "parameters": {PARAM: {"value": target, "unit": "mm"}}},
    )
    settle_s = await settle(session)
    if envelope.get("status") != "OK":
        await call(session, "query_object", {"doc": doc, "object": VARSET})
    return seconds, envelope, settle_s


async def main(path, n, out):
    log = {"path": path, "n": n, "param": PARAM, "runs": []}
    async with streamablehttp_client(URL, timeout=900, sse_read_timeout=900) as (r, w, _):
        async with ClientSession(r, w) as session:
            await session.initialize()
            _, opened = await call(session, "document_open", {"path": path})
            doc = opened["structured_content"]["doc"]
            _, varset = await call(session, "query_object", {"doc": doc, "object": VARSET})
            base = varset["structured_content"]["properties"][PARAM]
            value = base["value"] if isinstance(base, dict) else float(str(base).split()[0])
            log["base_value"] = value
            seconds, envelope, settle_s = await change(session, doc, value + DELTA)
            log["warm_up"] = {"seconds": round(seconds, 2), "status": envelope.get("status"), "settle_s": settle_s}
            print(json.dumps(log["warm_up"]), flush=True)
            for mode in ("unfrozen", "frozen"):
                if mode == "frozen":
                    seconds, envelope = await call(
                        session, "feature_freeze", {"doc": doc, "objects": [FUSE]}
                    )
                    log["freeze"] = {"seconds": round(seconds, 2), "status": envelope.get("status")}
                    await settle(session)
                for index in range(n):
                    target = value if index % 2 == 0 else value + DELTA
                    seconds, envelope, settle_s = await change(session, doc, target)
                    mutation = (envelope.get("structured_content") or {}).get("mutation") or {}
                    changed = [entry.get("name") for entry in mutation.get("changed", [])]
                    sample = {
                        "mode": mode,
                        "target": round(target, 4),
                        "seconds": round(seconds, 2),
                        "status": envelope.get("status"),
                        "detail": json.dumps(envelope.get("detail"))[:200],
                        "fuse_rebuilt": FUSE in changed,
                        "changed_n": len(changed),
                        "frozen": mutation.get("frozen"),
                        "settle_s": settle_s,
                    }
                    log["runs"].append(sample)
                    print(json.dumps(sample), flush=True)
            await call(session, "feature_unfreeze", {"doc": doc, "objects": [FUSE]})
            await settle(session)
    for mode in ("unfrozen", "frozen"):
        times = [run["seconds"] for run in log["runs"] if run["mode"] == mode and run["status"] == "OK"]
        log[f"median_{mode}"] = statistics.median(times) if times else None
        log[f"ok_{mode}"] = len(times)
    if log["median_unfrozen"] and log["median_frozen"]:
        log["ratio"] = log["median_frozen"] / log["median_unfrozen"]
    log["frozen_fuse_rebuilt"] = any(
        run["fuse_rebuilt"] for run in log["runs"] if run["mode"] == "frozen"
    )
    with open(out, "w") as handle:
        json.dump(log, handle, indent=1)
    print(json.dumps({k: v for k, v in log.items() if k != "runs"}), flush=True)


asyncio.run(main(sys.argv[1], int(sys.argv[2]), sys.argv[3]))
