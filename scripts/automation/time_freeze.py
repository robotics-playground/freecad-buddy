"""CAP-7 timing (decision 50): a fin parameter change with the heavy fuse unfrozen, then frozen.

Host script, MCP over the container relay; GUI host only, since the freeze tools exist only there.
Opens a private copy of the reference document (never an original) and changes
one fin parameter of ``sensor_parameters`` (``param``, default ``right_fin_round_radius``: it
feeds ``core_fins`` and not ``seat_plug``; ``axis_minus_x`` also feeds ``seat_plug``, which a
0.2 mm step turns into a null shape) by +DELTA and back, N times each way, first with
``sherpa_core_with_deck`` unfrozen and then frozen, in one FreeCAD session. Each sample records
the call's wall time and whether the fuse was rebuilt (listed in ``mutation.changed``). Writes
the JSON report to ``out.json`` (default ``timing.json``).

usage: uv run --no-sync python scripts/automation/time_freeze.py <copy> [n] [out.json] [param]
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
DEFAULT_PARAM = "right_fin_round_radius"
DELTA = 0.2


async def call(session, tool, args):
    """Return ``(seconds, envelope status, structured_content)`` of one tool call."""
    started = time.monotonic()
    res = await session.call_tool(tool, args)
    elapsed = time.monotonic() - started
    envelope = res.structuredContent or {}
    if envelope.get("status") != "OK":
        print(tool, envelope.get("status"), json.dumps(envelope.get("detail"))[:400], flush=True)
    return elapsed, envelope.get("status"), envelope.get("structured_content") or {}


async def fuse_volume(session, doc):
    _, _, props = await call(session, "query_mass_properties", {"doc": doc, "object": FUSE})
    return (props.get("volume") or {}).get("value")


async def main(path, n, out, param):
    log = {"path": path, "n": n, "param": param, "runs": []}
    async with streamablehttp_client(URL, timeout=600, sse_read_timeout=900) as (r, w, _):
        async with ClientSession(r, w) as session:
            await session.initialize()
            _, _, opened = await call(session, "document_open", {"path": path})
            doc = opened["doc"]
            _, _, varset = await call(session, "query_object", {"doc": doc, "object": VARSET})
            base = varset["properties"][param]
            # query_object renders a quantity as display text, e.g. "19.22 mm".
            value = base["value"] if isinstance(base, dict) else float(str(base).split()[0])
            log["base_value"] = base
            for mode in ("unfrozen", "frozen"):
                if mode == "frozen":
                    seconds, status, result = await call(
                        session, "feature_freeze", {"doc": doc, "objects": [FUSE]}
                    )
                    log["freeze"] = {"seconds": seconds, "status": status, "result": result}
                for index in range(n * 2):
                    target = value + DELTA if index % 2 == 0 else value
                    before = await fuse_volume(session, doc)
                    seconds, status, result = await call(
                        session,
                        "feature_set_parameters",
                        {
                            "doc": doc,
                            "feature": VARSET,
                            "parameters": {param: {"value": target, "unit": "mm"}},
                        },
                    )
                    mutation = result.get("mutation", {})
                    changed = [entry.get("name") for entry in mutation.get("changed", [])]
                    sample = {
                        "mode": mode,
                        "target": target,
                        "seconds": round(seconds, 2),
                        "status": status,
                        "fuse_rebuilt": FUSE in changed,
                        "fuse_volume_before": before,
                        "fuse_volume_after": await fuse_volume(session, doc),
                        "changed": changed,
                        "frozen": mutation.get("frozen"),
                    }
                    log["runs"].append(sample)
                    print(json.dumps(sample), flush=True)
            for mode in ("unfrozen", "frozen"):
                times = [run["seconds"] for run in log["runs"] if run["mode"] == mode]
                log[f"median_{mode}"] = statistics.median(times)
            log["ratio"] = log["median_frozen"] / log["median_unfrozen"]
            seconds, status, result = await call(
                session, "feature_unfreeze", {"doc": doc, "objects": [FUSE]}
            )
            log["unfreeze"] = {"seconds": seconds, "status": status, "result": result}
            await call(session, "document_close", {"doc": doc})
    with open(out, "w") as handle:
        json.dump(log, handle, indent=1, default=str)
    print(
        "median unfrozen",
        log["median_unfrozen"],
        "frozen",
        log["median_frozen"],
        "ratio",
        round(log["ratio"], 3),
    )


asyncio.run(
    main(
        sys.argv[1],
        int(sys.argv[2]) if len(sys.argv) > 2 else 3,
        sys.argv[3] if len(sys.argv) > 3 else "timing.json",
        sys.argv[4] if len(sys.argv) > 4 else DEFAULT_PARAM,
    )
)
