"""UAT driver for TC-19 (MCP steps only; screenshots are taken between parts with cua-driver).

usage: uv run --no-sync python uat_tc19.py <part>   part: a (TC-19-01), b (02+03), c (04), d (05),
e1 (07 before), e2 (07 edit + after), close. State between parts: uat-state.json. Evidence:
uat-<part>.json.
"""

import asyncio
import json
import os
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "uat-state.json")
MM = "mm"
SEL = (
    "import FreeCADGui as Gui\n"
    "result = [(s.DocumentName, s.ObjectName, list(s.SubElementNames))"
    " for s in Gui.Selection.getCompleteSelection(0)]"
)


def q(value):
    return {"value": value, "unit": MM}


class Run:
    def __init__(self, session, log):
        self.s = session
        self.log = log

    async def call(self, tool, args, label=None):
        res = await self.s.call_tool(tool, args)
        env = res.structuredContent or {}
        sc = env.get("structured_content") or {}
        entry = {
            "tool": tool,
            "args": args,
            "status": env.get("status"),
            "detail": env.get("detail"),
            "result": sc,
            "text": env.get("text", "")[:400],
        }
        if isinstance(entry["detail"], dict) and "data" in entry["detail"]:
            entry["detail"] = {k: v for k, v in entry["detail"].items() if k != "data"}
        self.log.append({"step": label or tool, **entry})
        print(f"## {label or tool}: {env.get('status')} {json.dumps(sc)[:300]}")
        return env.get("status"), sc, entry["detail"]

    async def py(self, doc, code, label):
        _, sc, _ = await self.call(
            "script_exec", {"doc": doc, "code": code, "recompute": False}, label
        )
        return sc.get("value_repr")


async def part_a(r, st):
    _, d, _ = await r.call("document_create", {"label": "tc19_frz"})
    doc = st["frz"] = d["doc"]
    _, o, _ = await r.call("document_create", {"label": "tc19_other"})
    other = st["other"] = o["doc"]
    st["other_name"] = o["name"]
    st["frz_name"] = d["name"]
    box = {"doc": doc, "kind": "box", "name": "Box", "length": q(10), "width": q(10), "height": q(10)}
    await r.call("feature_part_primitive", box)
    cyl = {"doc": doc, "kind": "cylinder", "name": "Cyl", "radius": q(3), "height": q(10)}
    await r.call("feature_part_primitive", cyl)
    await r.call("feature_part_primitive", {**box, "doc": other, "name": "B"})
    await r.py(
        other,
        "# select B.Face1 as the human\nimport FreeCADGui as Gui\nGui.Selection.clearSelection()\n"
        f"Gui.Selection.addSelection('{o['name']}', 'B', 'Face1')",
        "human selects B.Face1",
    )
    st["sel_before"] = await r.py(doc, SEL, "sel before")
    st["undo_before"] = await r.py(doc, "result = list(doc.UndoNames)", "undo before")
    await r.call("feature_freeze", {"doc": doc, "objects": ["Box"]}, "freeze 1")
    await r.call("feature_freeze", {"doc": doc, "objects": ["Box"]}, "freeze 2")
    await r.py(doc, "result = doc.Box.getStatusString()", "Box status")
    await r.py(doc, SEL, "sel after")
    await r.py(doc, "result = doc.Cyl.getStatusString()", "Cyl status")
    await r.py(
        other, "result = doc.B.getStatusString()", "other B status"
    )
    await r.py(doc, "result = list(doc.UndoNames)", "undo after freeze")
    await r.call(
        "feature_set_parameters",
        {"doc": doc, "feature": "Box", "parameters": {"Length": q(20)}},
        "typed edit of frozen Box",
    )
    await r.call(
        "feature_set_parameters",
        {"doc": doc, "feature": "Cyl", "parameters": {"Radius": q(0)}},
        "failing edit of Cyl",
    )
    await r.py(doc, "result = (doc.Box.getStatusString(), doc.Box.Length.Value)", "Box after abort")
    await r.call("document_undo", {"doc": doc}, "document_undo")
    await r.py(doc, "result = doc.Box.getStatusString()", "Box after undo")
    await r.py(doc, SEL, "sel at end")


async def part_b(r, st):
    doc = st["frz"]
    await r.call("verify_shape", {"doc": doc, "object": "Box"}, "verify_shape Box")
    await r.call(
        "export_step", {"doc": doc, "path": "/tmp/fcb-149/tc19-box.step", "objects": ["Box"]}
    )
    await r.call("document_save", {"doc": doc, "path": "/tmp/fcb-149/tc19-frz.FCStd"})
    await r.call("document_close", {"doc": doc})
    _, o, _ = await r.call("document_open", {"path": "/tmp/fcb-149/tc19-frz.FCStd"})
    doc = st["frz"] = o["doc"]
    await r.py(doc, "result = doc.Box.getStatusString()", "Box status after reopen")
    await r.call("feature_freeze", {"doc": doc, "objects": ["Box"]}, "freeze after reopen")
    await r.call("feature_unfreeze", {"doc": doc, "objects": ["Box"]}, "unfreeze")
    await r.call("document_recompute", {"doc": doc})
    await r.py(doc, "result = list(doc.Box.State)", "Box State after recompute")


async def part_c(r, st):
    _, d, _ = await r.call("document_create", {"label": "tc19_err"})
    doc = st["err"] = d["doc"]
    for name in ("Good", "Bad"):
        box = {"doc": doc, "kind": "box", "name": name, "length": q(10), "width": q(10), "height": q(10)}
        await r.call("feature_part_primitive", box)
    await r.call(
        "script_exec",
        {"doc": doc, "code": "# break Bad\ndoc.Bad.Length = 0\ndoc.recompute()\nresult = list(doc.Bad.State)"},
        "break Bad",
    )
    st["err_sel"] = await r.py(doc, SEL, "sel before")
    st["err_undo"] = await r.py(doc, "result = list(doc.UndoNames)", "undo before")
    await r.call("feature_freeze", {"doc": doc, "objects": ["Good", "Bad"]}, "freeze Good+Bad")
    await r.py(doc, SEL, "sel after first")
    await r.py(doc, "result = list(doc.UndoNames)", "undo after first")
    await r.call("feature_freeze", {"doc": doc, "objects": ["Good", "Nope"]}, "freeze with unknown")
    await r.py(doc, SEL, "sel after second")
    await r.py(doc, "result = list(doc.UndoNames)", "undo after second")


async def part_d(r, st):
    _, d, _ = await r.call("document_create", {"label": "tc19_gate"})
    doc = st["gate"] = d["doc"]
    box = {"doc": doc, "kind": "box", "name": "Box", "length": q(10), "width": q(10), "height": q(10)}
    await r.call("feature_part_primitive", box)
    await r.py(
        doc,
        "# gate: cylinders only\nimport FreeCADGui as Gui\n"
        "Gui.Selection.addSelectionGate('SELECT Part::Cylinder')\nresult = 'gated'",
        "set gate",
    )
    await r.call("feature_freeze", {"doc": doc, "objects": ["Box"]}, "freeze under gate")
    await r.py(doc, "result = doc.Box.getStatusString()", "Box status")
    await r.py(
        doc,
        "# drop the gate\nimport FreeCADGui as Gui\nGui.Selection.removeSelectionGate()\nresult = 1",
        "remove gate",
    )


async def part_e1(r, st):
    _, d, _ = await r.call("document_open", {"path": "/tmp/fcb-149/drawer-uat.FCStd"})
    doc = st["drawer"] = d["doc"]
    await r.call("view_fit_viewport", {"doc": doc})
    await r.py(
        doc,
        "# select duct_cover as the human\nimport FreeCADGui as Gui\nGui.Selection.clearSelection()\n"
        "Gui.Selection.addSelection(doc.Name, 'duct_cover')\n"
        "Gui.getDocument(doc.Name).Modified = False\nresult = 1",
        "select duct_cover",
    )
    st["drawer_sel"] = await r.py(doc, SEL, "sel before")
    await r.py(doc, "import FreeCADGui as Gui\nresult = Gui.getDocument(doc.Name).Modified", "Modified before")


async def part_e2(r, st):
    doc = st["drawer"]
    await r.call(
        "feature_set_parameters",
        {"doc": doc, "feature": "duct_pilot", "parameters": {"Length": q(0)}},
        "TC-16-04 edit",
    )
    await r.py(doc, SEL, "sel after")
    await r.py(doc, "import FreeCADGui as Gui\nresult = Gui.getDocument(doc.Name).Modified", "Modified after")


async def part_close(r, st):
    _, listing, _ = await r.call("document_list", {})
    for entry in listing.get("documents", []):
        await r.call("document_close", {"doc": entry["doc"]})


PARTS = {"a": part_a, "b": part_b, "c": part_c, "d": part_d, "e1": part_e1, "e2": part_e2,
         "close": part_close}


async def main(part):
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    log = []
    async with streamablehttp_client("http://127.0.0.1:18765/mcp", timeout=600, sse_read_timeout=900) as (rd, wr, _):
        async with ClientSession(rd, wr) as session:
            await session.initialize()
            await PARTS[part](Run(session, log), st)
    json.dump(st, open(STATE, "w"), indent=1)
    json.dump(log, open(os.path.join(HERE, f"uat-{part}.json"), "w"), indent=1, default=str)


asyncio.run(main(sys.argv[1]))
