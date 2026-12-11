"""CAP-6 live timing over MCP HTTP against the container GUI FreeCAD.

Opens the reference copy, then alternates per round: two single calls (sketch_create,
sketch_add_geometry), one batch of 4 steps, one batch of 8 steps. Wall clock per MCP call.
Usage: time_live.py <container path of copy> <rounds> <out json>
"""
import asyncio, json, statistics, sys, time
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

CIRCLE = [{"kind": "circle", "center": [0, 0], "radius": {"value": 5.0, "unit": "mm"}}]
CONS = [
    {"type": "Coincident", "first": 0, "first_pos": 3, "second": -1, "second_pos": 1},
    {"type": "Radius", "first": 0, "value": {"value": 5.0, "unit": "mm"}},
]


def pair(name):
    return [
        {"tool": "sketch_create", "params": {"name": name, "plane": "XY"}},
        {"tool": "sketch_add_geometry", "params": {"sketch": name, "geometry": CIRCLE, "constraints": CONS}},
    ]


def steps(tag, n):
    out = []
    for i in range(n // 2):
        out += pair(f"{tag}{i}")
    return out


async def call(s, tool, args):
    t = time.perf_counter()
    res = await s.call_tool(tool, args)
    dt = time.perf_counter() - t
    sc = res.structuredContent or {}
    status = sc.get("status") if "status" in sc else json.loads(res.content[0].text).get("status")
    if status != "OK":
        raise RuntimeError(f"{tool}: {res.content[0].text[:600]}")
    return dt, sc


async def main(path, rounds, out):
    rep = {"copy": path, "rounds": rounds, "single": [], "batch4": [], "batch8": []}
    async with streamablehttp_client("http://127.0.0.1:18765/mcp", timeout=600, sse_read_timeout=1200) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            _, sc = await call(s, "document_open", {"path": path})
            doc = (sc.get("structured_content") or sc).get("doc")
            rep["doc"] = doc
            # Untimed warm-up: one single pair fills the fingerprint cache.
            for st in pair("Warm"):
                await call(s, st["tool"], {"doc": doc, **st["params"]})
            for k in range(rounds):
                for st in pair(f"S{k}x"):
                    dt, _ = await call(s, st["tool"], {"doc": doc, **st["params"]})
                    rep["single"].append(dt)
                dt, sc = await call(s, "document_batch", {"doc": doc, "steps": steps(f"B{k}q", 4)})
                rep["batch4"].append(dt)
                dt, sc = await call(s, "document_batch", {"doc": doc, "steps": steps(f"E{k}q", 8)})
                rep["batch8"].append(dt)
                print(k, rep["single"][-2:], rep["batch4"][-1], rep["batch8"][-1], flush=True)
            await call(s, "document_close", {"doc": doc})
    one = statistics.median(rep["single"])
    rep["median_one_call"] = one
    for key in ("batch4", "batch8"):
        m = statistics.median(rep[key])
        rep[f"median_{key}"] = m
        rep[f"{key}_over_one_call"] = m / one
    rep["n_steps_as_singles_4"] = 4 * one
    rep["n_steps_as_singles_8"] = 8 * one
    open(out, "w").write(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=2))


asyncio.run(main(sys.argv[1], int(sys.argv[2]), sys.argv[3]))
