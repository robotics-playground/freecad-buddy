"""CAP-7 raw rebuild timing: FreeCAD's own recompute after a fin change, fuse unfrozen then frozen.

The typed fin change cannot pass on the reference copy in this container (seat_plug turns null on
any sensor_parameters change, decision 41 note), so this times the recompute itself inside
FreeCAD (probe/p5_recompute.py) through script_exec, n samples each way, in one session, on the
open document named ``ref``. Writes timing-raw.json.
"""

import asyncio
import json
import os
import statistics
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

HERE = os.path.dirname(os.path.abspath(__file__))
FUSE = "sherpa_core_with_deck"
PROBE = "/repo/tests/uat/run/2026-12-11-s14-9-verify/p5_recompute.py"


async def call(session, tool, args):
    res = await session.call_tool(tool, args)
    env = res.structuredContent or {}
    return env.get("status"), env.get("detail"), env.get("structured_content") or {}


async def main(n):
    log = {"n": n, "samples": []}
    async with streamablehttp_client(
        "http://127.0.0.1:18765/mcp", timeout=900, sse_read_timeout=900
    ) as (r, w, _):
        async with ClientSession(r, w) as session:
            await session.initialize()
            _, _, listing = await call(session, "document_list", {})
            doc = next(d["doc"] for d in listing["documents"] if d["name"] == "ref")
            for mode in ("unfrozen", "frozen"):
                if mode == "frozen":
                    status, detail, result = await call(
                        session, "feature_freeze", {"doc": doc, "objects": [FUSE]}
                    )
                    log["freeze"] = {"status": status, "detail": detail, "result": result}
                for index in range(n):
                    value = 0.7 if (index + (n if mode == "frozen" else 0)) % 2 == 0 else 0.5
                    code = f"# CAP-7 raw rebuild {mode}\nVALUE = {value}\nexec(open('{PROBE}').read())"
                    status, detail, result = await call(
                        session,
                        "script_exec",
                        {"doc": doc, "code": code, "recompute": False, "timeout_s": 600},
                    )
                    sample = {"mode": mode, "status": status, "detail": detail}
                    try:
                        sample.update(eval(result.get("value_repr") or "{}"))  # noqa: S307
                    except Exception:  # noqa: BLE001 - keep the raw text
                        sample["value_repr"] = result.get("value_repr")
                    log["samples"].append(sample)
                    print(json.dumps(sample), flush=True)
            status, detail, result = await call(
                session, "feature_unfreeze", {"doc": doc, "objects": [FUSE]}
            )
            log["unfreeze"] = {"status": status, "detail": detail, "result": result}
    for mode in ("unfrozen", "frozen"):
        times = [s["seconds"] for s in log["samples"] if s["mode"] == mode and "seconds" in s]
        log[f"median_{mode}"] = statistics.median(times) if times else None
    if log["median_unfrozen"] and log["median_frozen"] is not None:
        log["ratio"] = log["median_frozen"] / log["median_unfrozen"]
    json.dump(log, open(os.path.join(HERE, "cap7-timing.json"), "w"), indent=1, default=str)
    print("medians", log["median_unfrozen"], log["median_frozen"], log.get("ratio"))


asyncio.run(main(int(sys.argv[1]) if len(sys.argv) > 1 else 3))
