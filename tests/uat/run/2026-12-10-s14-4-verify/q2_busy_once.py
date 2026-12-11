"""Q2 (verifier): a typed mutation refused with bridge.busy behind a 70 s script, re-sent once.

Default QueueLimit (60 s). Checks: refusal envelope and timing, object absent after refusal,
present exactly once after re-send, marker written by the long script, audit lines per tool.
"""

import asyncio
import json
import subprocess
import time

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

URL = "http://127.0.0.1:18765/mcp"
AUDIT = "/home/cua/.local/share/FreeCAD/v26-3/freecad-buddy/audit.jsonl"
BOX = {"kind": "box", "name": "q2box", "length": {"value": 10, "unit": "mm"},
       "width": {"value": 20, "unit": "mm"}, "height": {"value": 30, "unit": "mm"}}
LONG = ("import time\ntime.sleep(70)\n"
        "m = doc.addObject('App::FeaturePython', 'q2marker')\n"
        "m.addProperty('App::PropertyString', 'Marker')\nm.Marker = 'long-script-done'\n"
        "result = 'slept 70'")


def audit_lines() -> list[dict]:
    out = subprocess.run(["docker", "exec", "-u", "cua", "fcb-desktop", "cat", AUDIT],
                         capture_output=True, text=True, check=True).stdout
    return [json.loads(line) for line in out.splitlines() if line.strip()]


async def call(s, name, args, label, t0):
    start = time.monotonic()
    res = await s.call_tool(name, args)
    env = res.structuredContent or {"status": res.content[0].text.split(":")[0],
                                     "text": res.content[0].text}
    took = time.monotonic() - start
    print(f"[t={start - t0:6.2f}s {label}] {name} took={took:.2f}s status={env.get('status')} "
          f"detail={json.dumps(env.get('detail'))[:400]}", flush=True)
    return env, took


async def names(s, doc, label, t0) -> list:
    env, _ = await call(s, "script_exec", {"doc": doc, "code": "result = sorted(o.Name for o in doc.Objects)"}, label, t0)
    return eval(env["structured_content"]["value_repr"])  # noqa: S307 - our own repr of a list of str


async def main():
    t0 = time.monotonic()
    async with streamablehttp_client(URL, timeout=30, sse_read_timeout=900) as (r1, w1, _), \
            streamablehttp_client(URL, timeout=30, sse_read_timeout=900) as (r2, w2, _):
        async with ClientSession(r1, w1) as a, ClientSession(r2, w2) as b:
            await a.initialize()
            await b.initialize()
            created, _ = await call(a, "document_create", {"label": "q2busy"}, "create", t0)
            doc = created["structured_content"]["doc"]
            before = len(audit_lines())
            slow = asyncio.create_task(call(a, "script_exec", {"doc": doc, "code": LONG}, "A long", t0))
            await asyncio.sleep(2)
            refused, took = await call(b, "feature_part_primitive", {"doc": doc, **BOX}, "B box", t0)
            assert refused["status"] == "TIMEOUT", refused
            assert refused["detail"]["code"] == "bridge.busy", refused
            assert refused["detail"]["data"]["started"] is False, refused
            assert 59 < took < 63, took
            long_env, long_took = await slow
            assert long_env["status"] == "OK", long_env
            names1 = await names(b, doc, "objects after refusal", t0)
            print("objects after refusal:", names1)
            assert names1 == ["q2marker"], names1
            resent, _ = await call(b, "feature_part_primitive", {"doc": doc, **BOX}, "B resend", t0)
            assert resent["status"] == "OK", resent
            names2 = await names(b, doc, "objects after resend", t0)
            print("objects after resend:", names2)
            assert names2 == ["q2box", "q2marker"], names2
            marker, _ = await call(b, "query_object", {"doc": doc, "object": "q2marker"}, "marker", t0)
            assert "long-script-done" in json.dumps(marker), marker
            new = audit_lines()[before:]
            per_tool: dict = {}
            for rec in new:
                per_tool.setdefault(rec["tool"], []).append(rec["event"] + ":" + rec.get("verify_verdict", "before"))
            print("audit lines since create:", json.dumps(per_tool))
            prim = [rec for rec in new if rec["tool"] == "feature_part_primitive"]
            applied = [rec for rec in prim if rec["event"] == "mutation" and "verify_verdict" in rec]
            print("feature_part_primitive events:", [(rec["event"], rec["ts"]) for rec in prim])
            assert len(applied) == 1, prim
            await call(a, "document_close", {"doc": doc}, "close", t0)
    print("Q2 PASS")


asyncio.run(main())
