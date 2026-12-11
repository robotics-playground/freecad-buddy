# TC-19: Freeze and unfreeze, and the GUI state after a rollback

Proves Story 14.9 in the live GUI. `feature_freeze` and `feature_unfreeze` drive FreeCAD's own
`Std_ToggleFreeze` once on exactly the objects whose state differs, give the human's selection
back, and stay outside the AD-5 bracket. A frozen heavy fuse is not rebuilt when an input
changes (CAP-7). After a failed typed edit that rolls back by proof, the selection, the title and
the Model tree are as before (D-4).

Every envelope field is a claim of the code under test. The freeze state is read back with
`script_exec` (`getStatusString()`), and the closing `cua-driver` capture of the FreeCAD window is
the result of each scenario.

**Host**: GUI through the H2 proxy in `fcb-desktop`. `script_exec` is on (the default).

## Preconditions

- [ ] The installed addon is the image's copy of the code under test (verify: `docker exec -u cua fcb-desktop sha256sum $FCB_USER_DIR/Mod/FreeCADBuddy/freecad_buddy/usecases/freeze.py` equals the `sha256sum` of `dist/addon/freecad_buddy/usecases/freeze.py` on the host after `scripts/build_addon.py --release`)
- [ ] No document is open in the GUI (verify: `mcp document_list` returns no document)
- [ ] The GUI proxy lists both tools (verify: the MCP `tools/list` of `freecad-buddy-docker` names `feature_freeze` and `feature_unfreeze`)
- [ ] Private copies exist, and no original under `3d-printer-ender2v2` is opened or saved (verify: `ls $RUN_DIR/evidence/ref-copy.FCStd $RUN_DIR/evidence/drawer-copy.FCStd`)
- [ ] `cua-driver` can drive the FreeCAD window (verify: `echo '{"pid":<pid>,"window_id":<wid>}' | "$FCB_CUA" get_window_state` returns an element tree)

The helper `sel` below is `script_exec` with
`code: "import FreeCADGui as Gui\nresult = [(s.DocumentName, s.ObjectName, list(s.SubElementNames)) for s in Gui.Selection.getCompleteSelection(0)]"`.

---

### TC-19-01: A freeze toggles once, keeps the selection, and adds no undo entry

**Priority**: Critical
**Design Ref**: spine AD-38; `mcp-tools-design.md` §3.11

**Given** a new document `tc19_frz` with a 10 mm cube `Box` and a cylinder `Cyl` made by the primitive tool, and a second document `tc19_other` with a cube `B` — verify: each call returns `OK`  
**And** the human selected `tc19_other.B.Face1` — verify: `script_exec` `import FreeCADGui as Gui; Gui.Selection.clearSelection(); Gui.Selection.addSelection("<other name>", "B", "Face1")`; `sel` returns that one entry  
**And** the undo list of `tc19_frz` is recorded — verify: `script_exec` `result = list(doc.UndoNames)`

**When** `Box` is frozen twice  
```
mcp feature_freeze { doc: <handle>, objects: ["Box"] }
mcp feature_freeze { doc: <handle>, objects: ["Box"] }
```

**Then** the first call froze it — verify: `status` `OK`; `objects` is `[{name: "Box", state: "frozen", status: null, toggled: true}]`; `frozen` is `["Box"]`; `script_exec` `result = doc.Box.getStatusString()` returns `"Freezed"`  
**And** the second call changed nothing — verify: `status` `OK`; `objects[0].toggled` is `false`  
**And** the human's selection is back — verify: `sel` returns the `tc19_other.B.Face1` entry only; `script_exec` `result = doc.Cyl.getStatusString()` is not `"Freezed"` and `B` in `tc19_other` is not frozen  
**And** the freeze added no undo entry the agent's next `document_undo` would consume — verify: `script_exec` `result = list(doc.UndoNames)` holds no `Toggle freeze` entry, and no entry the recorded list lacks other than `script_exec`'s own  
**And** a typed edit of the frozen object is refused before the bracket — verify: `mcp feature_set_parameters { doc: <handle>, feature: "Box", parameters: { Length: { value: 20, unit: "mm" } } }` returns `INVALID_INPUT` whose message ends `is read-only` and carries no `mutation` block; `script_exec` `result = [doc.Box.getStatusString(), doc.Box.Length.Value]` returns `["Freezed", 10.0]`  
**And** an aborted mutation of another object leaves it frozen — verify: `mcp feature_set_parameters { doc: <handle>, feature: "Cyl", parameters: { Radius: { value: 0, unit: "mm" } } }` returns non-`OK` with `mutation.rolled_back` `true`; `doc.Box.getStatusString()` is still `"Freezed"`  
**And** `document_undo` does not revert the freeze — verify: `mcp document_undo { doc: <handle> }` returns `OK`; `doc.Box.getStatusString()` is still `"Freezed"`  
**And** *(visual)* the tree shows `Box` with FreeCAD's frozen overlay and no dialog is open — verify: `echo '{"pid":<pid>,"window_id":<wid>,"screenshot_out_file":"$RUN_DIR/evidence/tc-19-01.png"}' | "$FCB_CUA" get_window_state`, then `Read` the PNG

**Cleanup**: `mcp document_close` for both documents

---

### TC-19-02: A frozen object is reported stale and survives save and reopen

**Priority**: Critical
**Design Ref**: spine AD-38; Story 14.7b (`stale.frozen`)

**Given** `tc19_frz` with `Box` frozen as in TC-19-01 — verify: `feature_freeze` returns `OK` with `toggled: true`

**When** the frozen object is measured, exported, saved, closed and reopened  
```
mcp verify_shape { doc: <handle>, object: "Box" }
mcp export_step { doc: <handle>, objects: ["Box"], path: "$RUN_DIR_C/evidence/tc19-box.step" }
mcp document_save { doc: <handle>, path: "$RUN_DIR_C/evidence/tc19-frz.FCStd" }
mcp document_close { doc: <handle> }
mcp document_open { path: "$RUN_DIR_C/evidence/tc19-frz.FCStd" }
```

**Then** both reads warn — verify: `verify_shape` and `export_step` carry a warning with `id` `stale.frozen` naming `Box`  
**And** the reopened document reads frozen — verify: `script_exec` `result = doc.Box.getStatusString()` returns `"Freezed"`; `feature_freeze { objects: ["Box"] }` returns `toggled: false`

**Cleanup**: `mcp document_close { doc: <handle> }`

---

### TC-19-03: An unfrozen object joins the unverified set and the next recompute rebuilds it

**Priority**: Critical
**Design Ref**: spine AD-38 as amended by decision 50 (Q1); AD-5 close

**Given** the reopened `tc19-frz.FCStd` from TC-19-02 with `Box` frozen

**When** `Box` is unfrozen, then the document is recomputed  
```
mcp feature_unfreeze { doc: <handle>, objects: ["Box"] }
mcp document_recompute { doc: <handle> }
```

**Then** the unfreeze reports the set — verify: `status` `OK`; `objects` is `[{name: "Box", state: "unfrozen", status: null, toggled: true}]`; `unverified` is `["Box"]`; `frozen` is `[]`; `text` names `document_recompute`  
**And** the recompute closes it — verify: `document_recompute` returns `OK` with `unverified` `[]`; `script_exec` `result = list(doc.Box.State)` holds no `Touched`

**Cleanup**: `mcp document_close { doc: <handle> }`

---

### TC-19-04: An object in error and an unknown name change nothing

**Priority**: High
**Design Ref**: spine AD-38; `mcp-tools-design.md` §3.11

**Given** a new document `tc19_err` with cubes `Good` and `Bad`, and `Bad` broken — verify: `script_exec` `doc.Bad.Length = 0; doc.recompute(); result = list(doc.Bad.State)` holds `Invalid`  
**And** the selection and the undo list are recorded — verify: `sel`; `script_exec` `result = list(doc.UndoNames)`

**When** the two calls run  
```
mcp feature_freeze { doc: <handle>, objects: ["Bad", "Good"] }
mcp feature_freeze { doc: <handle>, objects: ["Nope"] }
```

**Then** the first reports the error and freezes the other — verify: `status` `OK`; the `Bad` entry has `state` `error`, a non-empty `status` and `toggled` `false`; the `Good` entry has `toggled` `true`  
**And** the second is refused — verify: `status` `INVALID_INPUT`; `detail.message` names `Nope`  
**And** the refused call changed nothing — verify: `sel` and `list(doc.UndoNames)` equal the recorded values

**Cleanup**: `mcp document_close { doc: <handle> }`

---

### TC-19-05: A gated selection is reported, never a silent success

**Priority**: High
**Design Ref**: spine AD-38; `Gui/Selection/Selection.cpp` selection gate

**Given** a new document `tc19_gate` with a cube `Box`, and a selection gate that accepts only cylinders, as a task dialog sets one — verify: `script_exec` `import FreeCADGui as Gui; Gui.Selection.addSelectionGate("SELECT Part::Cylinder"); result = "gated"`

**When** `Box` is frozen  
```
mcp feature_freeze { doc: <handle>, objects: ["Box"] }
```

**Then** the call fails honestly — verify: `status` `SPEC_FAILED`; `detail.code` `freeze.not_applied`; `detail.objects` `["Box"]`; `objects[0]` has `state` `unfrozen` and `toggled` `false`  
**And** nothing changed — verify: `doc.Box.getStatusString()` is not `"Freezed"`

**Cleanup**: `script_exec` `import FreeCADGui as Gui; Gui.Selection.removeSelectionGate(); result = "ok"`; `mcp document_close { doc: <handle> }`

---

### TC-19-06: CAP-7, the frozen fuse is not rebuilt and the change is faster

**Priority**: Critical
**Design Ref**: SPEC CAP-7; decision 50 (Q3)

**Given** FreeCAD was restarted, and `$RUN_DIR/evidence/ref-copy.FCStd` is a private copy of the reference COPY

**When** the timing script changes the fin parameter `sensor_parameters.right_fin_round_radius` (it feeds `core_fins`, not `seat_plug`) n=3 times each way with `sherpa_core_with_deck` unfrozen, then frozen, in one session  
```
uv run --no-sync python scripts/automation/time_freeze.py <container path of ref-copy.FCStd> 3
```
On FreeCAD 26.3 in `fcb-desktop` (2026-12-11) any `sensor_parameters` change leaves `seat_plug` a null shape on this copy, so the typed change rolls back from the snapshot in both modes and runs past its budget. Then record the typed run as `NOT RUN` (cause: fixture) and time FreeCAD's own recompute instead, as `tests/uat/run/2026-12-11-s14-9-builder/time_raw.py` does; apply the same two Thens to its samples.

**Then** the frozen fuse is not rebuilt — verify: in `timing.json`, after each frozen change `sherpa_core_with_deck` is not in `mutation.changed` and its volume is unchanged (FreeCAD leaves a frozen object `Up-to-date`, not `Touched`)  
**And** the frozen median is at most 40 % of the unfrozen median — verify: the two medians in `timing.json`; record both

---

### TC-19-07: After a proven rollback the selection, title and tree are as before (D-4)

**Priority**: Critical
**Design Ref**: deferred-work D-4; decision 50 (Q2); `usecases/transaction.py` `_bracket`

**Given** `$RUN_DIR/evidence/drawer-copy.FCStd` is open and unmodified, with `duct_cover` selected — verify: `document_open` returns `OK`; `script_exec` `import FreeCADGui as Gui; Gui.Selection.clearSelection(); Gui.Selection.addSelection(doc.Name, "duct_cover"); result = Gui.getDocument(doc.Name).Modified` returns `false`  
**And** the before state is captured — verify: `sel`; capture to `$RUN_DIR/evidence/tc-19-07-before.png`

**When** the TC-16-04 edit runs  
```
mcp feature_set_parameters { doc: <handle>, feature: "duct_pilot", parameters: { Length: { value: 0, unit: "mm" } } }
```

**Then** the rollback is proven — verify: `mutation.rolled_back` `true`; `mutation.rollback_proven` `"rolled_back_verified"`  
**And** the selection is as before — verify: `sel` returns the `duct_cover` entry only  
**And** the title has no `*` — verify: `script_exec` `import FreeCADGui as Gui; result = Gui.getDocument(doc.Name).Modified` returns `false`  
**And** *(visual)* the Model tree has the same expanded rows and scroll position, and the title bar shows no `*` — verify: capture to `$RUN_DIR/evidence/tc-19-07-after.png`, `Read` both PNGs and compare the tree panel and the title

**Cleanup**: `mcp document_close { doc: <handle> }` (never saved)
