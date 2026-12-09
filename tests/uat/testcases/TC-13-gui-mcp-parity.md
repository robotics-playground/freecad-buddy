# TC-13: GUI and MCP Parity

Proves that MCP and the FreeCAD GUI are two views of the SAME document, not two systems that
happen to agree. Three directions are graded. Direction A: what MCP reports equals what FreeCAD
shows — tree, identity, visibility, geometry, placement, render, error state. Direction B: a
mutation issued through MCP appears in the FreeCAD tree, viewport, and property panel. Direction C:
a change made by hand in the GUI is observed by MCP. A number that matches a number proves nothing
on its own, so every geometry or render scenario here also reads the pixels.

TC-12 grades GUI workflows end to end. This file grades the AGREEMENT between the two surfaces, so
some subjects overlap (visibility, recompute, close) and the assertions do not: TC-12 asks "did the
GUI action work", TC-13 asks "do both sides report the same state".

**Host**: GUI through the H2 proxy for every scenario. Every scenario needs the live FreeCAD window,
because the parity claim is graded against a `cua-driver` capture of that window.

### Rule 0 — the MCP bridge is the code under test, so its output is never the test result

We are BUILDING the MCP bridge. Parity is the claim that the MCP view and the GUI view agree. If
that claim is checked using MCP output, the bridge has been asked to confirm itself. Commit
`636fb8a` fixed exactly that class of defect: the bridge reported a successful fit while the part
occupied roughly 5 % of the viewport.

| Rank | Artifact | Trust |
| --- | --- | --- |
| 1 | A `cua-driver` pixel capture of the real FreeCAD window, `Read` and judged by the agent | The test result |
| 2 | `cua-driver` accessibility-tree reads, filesystem, exit codes, logs | Corroborating |
| 3 | MCP envelope fields, statuses, `query_screenshot` renders | **Claims under test, never evidence** |

The asymmetry is deliberate. In every scenario below the GUI is the referent and the MCP report is
the thing judged against it. Never the reverse. Where the two disagree, the window wins, and the
disagreement is written to `$RUN_DIR/bugs.md` as a finding against the bridge.

## Preconditions
- [ ] The hidden box fixture exists. FreeCAD 26.3 honours the `Visibility` stored in `Document.xml`, and `box-10-20-30` stores `true`, so the golden opens visible (on 1.1.x a file with no `GuiDocument.xml` opened hidden). Make a copy saved hidden, in the run folder (verify: `unzip -p "$RUN_DIR/evidence/box-hidden.FCStd" Document.xml | grep -A1 '"Visibility"'` shows `false`):
  ```bash
  docker exec -u cua fcb-desktop sh -c 'cd /tmp && FREECAD_USER_HOME=/tmp/fx fcb-py -c "import FreeCAD; d = FreeCAD.openDocument(\"/repo/benchmarks/g0/golden-models/box-10-20-30.FCStd\"); d.getObject(\"Box\").Visibility = False; d.saveAs(\"$RUN_DIR_C/evidence/box-hidden.FCStd\")"'
  ```
- [ ] FreeCAD 26.3 installed (verify: `docker exec -u cua fcb-desktop ls /opt/freecad/AppRun`); the build under test is the live version: `query_capabilities.freecad_version`, read once at the start of the run and written `<live version>` below
- [ ] FreeCAD GUI is open (verify: `docker exec -u cua fcb-desktop pgrep -af '^/opt/freecad/usr/bin/freecad'` lists one process, and `list_windows` for that pid gives a title ending `FreeCAD <live version>`)
- [ ] The MCP proxy serves `:8765` — the addon auto-spawns it on FreeCAD start (verify: `docker exec -u cua fcb-desktop ss -ltnp | grep ":8765"` returns a row). No manual `serve` command.
- [ ] `cua-driver` is reachable and in the interactive session (verify: `"$FCB_CUA" status` reports `Cua Driver daemon is running`)
- [ ] The FreeCAD `(pid, window_id)` pair is RE-RESOLVED for this run (verify: `echo '{"pid":<PID>}' | "$FCB_CUA" list_windows` returns the window whose `title` ends `FreeCAD <live version>`). Both values change between FreeCAD restarts. Never carry a `pid` or `window_id` from a previous run or a previous test file.
- [ ] The render ladder is usable (verify: `mcp query_capabilities {}` returns `render` = `gui_constructed`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] Golden and fault `.FCStd` files have no `GuiDocument.xml` and open with every object hidden. After each `document_open` of such a file, and before any fit or render of it, run **Show All**: press the `Show All Objects` leaf of View > Visibility by `element_token` (test-plan §6, "Menu route"). A fit before it returns `SPEC_FAILED view_fit.nothing_to_frame`. Rule 5 names the scenarios where the hidden state is the subject.

### Rule 1 — every MCP `path` argument is ABSOLUTE

A relative `path` resolves against FreeCAD's own working directory, which is
`/home/cua`, and the open fails. Write
`$PROJECT_ROOT/benchmarks/g0/golden-models/box-10-20-30.FCStd`, never
`benchmarks/g0/golden-models/box-10-20-30.FCStd`. Shell `rm` and `ls` stay repository-relative;
only the MCP argument must be absolute.

### Rule 2 — element tokens shift between snapshots, and an adjacent token may be the RENAME EDITOR

Observed on 2026-09-12: in one snapshot token `:160` was the `BoxHole` TreeItem. After a
re-snapshot, token `:161` was the model tree's inline rename editor. A `space` keystroke sent to it
typed a space into the object's Label, and `query_tree_summary` immediately reported
`label: " "`. `Ctrl+Z` delivered with `delivery_mode:"foreground"` restored the original label.

So, in every scenario below:
- Take a fresh `get_window_state` immediately before each action.
- Select the target by BOTH `role == "TreeItem"` AND its `label`. A row index alone is not a match.
- Never reuse a token across a re-snapshot, even within one step.

### Rule 3 — `effect: "unverifiable"` is not a verdict

Both directions of the asymmetry are confirmed on FreeCAD 26.3. A tree-targeted `press_key` with
`space` returned `effect:"unverifiable"` with `escalation:{reason:"delivery_failed",
target:"foreground"}` and DID land — `query_tree_summary` flipped the `Box` line to start `v `. A
viewport-targeted `press_key` (camera key `0`) returned `effect:"unverifiable"` and did NOT land —
the camera was unchanged in a fresh screenshot. Never record a pass from a delivered action and
never record a failure from an `unverifiable` result. Verify the postcondition through MCP state or
a fresh screenshot, in every case.

### Rule 4 — the reliable GUI route is a toolbar button by `element_token`

Confirmed present in the UIA tree with `route: accessibility`: `Fit All` (label exactly `Fit All`),
`Fit Selection`, `Standard Views`, `Align to Selection`, `Draw Style`, `Selection Filter`,
`Tree View Actions`, `Measure`, `New Document`, `Open…`, `Save`.

**These buttons exist only while a document is open.** With no document open they are absent from
the tree. That is a precondition of the scenarios that use them, not a defect.

Confirmed UNRELIABLE or refused on FreeCAD 26.3, recorded so no scenario wastes a run on them:
- The menu-path call is refused for every Qt top-level menu item, and `["View","Fit All"]` names a
  leaf that is not a direct child of `View`: it sits under the `Standard Views` submenu (capital V,
  `Workbench.cpp:707-709`). Press the leaf by `element_token` instead, or use the toolbar button.
- Never open a modal dialog through a menu press or a toolbar button by `element_token`
  (`Open…`, Edit > Preferences): the UIA call blocks until the dialog closes and the UIA provider
  stays busy (`freecad-gui-e2e-harness.md` §3). Open a file in the GUI through the Start page
  **Recent Files** entry, or by launching FreeCAD with the file path as its argument.
- Qt renders an open menu as a popup that is NOT a separate top-level window. `list_windows` still
  reports only the main window and the popup's items never enter the main window's UIA tree, so
  submenu children cannot be enumerated from a snapshot.
- `press_key` with `space` on a tree row lands sometimes and not others, even with
  `delivery_mode:"foreground"`. Always confirm with `query_tree_summary`.
- `press_key` to the 3D viewport does not land, even foreground.

### Rule 5 — golden models ship hidden, and mutated fixtures close WITHOUT saving

Every golden model ships with `Visibility=false`: the files carry no `GuiDocument.xml`. A default
`query_screenshot` therefore returns
`{"render":{"available":true,"empty_scene":true},"scene":{"rendered_objects":[]}}` with no
`resource_link`, which is correct behavior, and `view_fit_viewport` returns `SPEC_FAILED
view_fit.nothing_to_frame`. So run **Show All** (Preconditions) before any fit or render of a
golden document. Where the hidden state is the subject — the hidden leg of TC-13-03, TC-13-09 and
the start state of TC-13-14 — do not run Show All before that leg: accept the
`view_fit.nothing_to_frame` refusal and frame with the GUI `Fit All` toolbar button. Every render
scenario in this file passes `view.include`. Every scenario that mutates a golden model closes it
with `document_close` and never calls `document_save`, so the committed fixture keeps its on-disk
state.

### Shared viewport-capture recipe

Every scenario that compares against the live viewport captures it with `cua-driver`, which does not
raise, restack, or focus the FreeCAD window, so the user's active window stays where it is.

```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-NN-<name>.png"}' | "$FCB_CUA" get_window_state
```

Forbidden in every scenario below: `wmctrl -a`, `xdotool windowactivate`, `kill -KILL`.

---

### TC-13-01: Tree parity — the MCP node set equals the GUI Model tree

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §3.2 (query_tree_summary), `integration-mcp-freecad.md` §3 (GUI mode, addon lifecycle)

**Given** `box40-hole-r5` is open — verify: `mcp document_open {path:"$PROJECT_ROOT/benchmarks/g0/golden-models/box40-hole-r5.FCStd"}` returns a handle  
**And** the FreeCAD Model tree is exposed in the accessibility tree — verify: `echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state` lists a `Tree` role element  

**When** the MCP node set is read  
```bash
mcp query_tree_summary {doc:<handle>, depth:2}
```
Record every node `name` and `label`.
**And** the GUI is snapshotted and its tree rows extracted  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-01-tree.png"}' | "$FCB_CUA" get_window_state
```
From the returned elements, keep only those whose `role` is `TreeItem` and record each `label`.
**And** the PNG from the snapshot is read and the model tree panel read directly  

**Then** the object node is present on both sides — verify: the MCP read names `BoxHole` and the `TreeItem` set contains a row labelled `BoxHole`. The object in `box40-hole-r5` is named `BoxHole`, NOT `Cut`  
**And** the document root agrees — verify: the `TreeItem` set contains a row for the document, and `mcp document_list {}` reports one entry whose label matches that row  
**And** node counts agree — verify: the count of shape-bearing nodes in the MCP read equals the count of object rows in the snapshot, after excluding the document root row  
**And** no MCP-only node — verify: every `name` reported by the MCP read has a `TreeItem` row with a matching `label` in the snapshot  
**And** no GUI-only node — verify: every object `TreeItem` row in the snapshot appears in the MCP output; a row with no MCP node is a parity defect, not a filter  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the GUI Model panel is the referent for the node set — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-01-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` the PNG and write down the rows you can see in the Model panel. Confirm the `TreeItem` labels match those rows one for one, and that the MCP node set matches the rows you read. Do not pass on the element list alone. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Do not save. The fixture must keep its shipped state.

---

### TC-13-02: Object identity parity — name and type agree with the status bar and the property panel

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §3.2 (query_object), `data-contracts-design.md` §9 (error field)

**Given** `box40-hole-r5` is open — verify: `mcp query_tree_summary {doc:<handle>}` names `BoxHole`  
**And** the GUI status bar is present in the accessibility tree — verify: `echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state` lists a `StatusBar` or a bottom `Text` element  

**When** the MCP identity is read  
```bash
mcp query_object {doc:<handle>, object:"BoxHole"}
```
Record `name`, `type`, `label`, and `error`.
**And** the tree is re-snapshotted and the `BoxHole` row selected with a foreground pixel click (test-plan §6, "Tree row toggle")  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-rows.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"x":<BoxHole row x>,"y":<BoxHole row y>,"delivery_mode":"foreground"}' | "$FCB_CUA" click
```
**And** the window is re-snapshotted and the status bar text and property panel read  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-02-selected.png"}' | "$FCB_CUA" get_window_state
```
The property panel is bottom-left, Data tab, with a `Base` group holding `Placement` and `Label`
rows.

**Then** the internal name agrees — verify: the MCP `name` is `BoxHole` and the status bar reads `Valid, Internal name: BoxHole`  
**And** the status bar also confirms validity — verify: the status bar text begins `Valid,`, and the MCP `error` is null or absent. A `Valid` status bar with a non-null MCP `error` is a parity defect  
**And** the label agrees — verify: the MCP `label` equals the value in the property panel `Label` row and equals the `TreeItem` label used for the selection  
**And** the type is reported — verify: the MCP `type` is a non-empty FreeCAD type string, and the object it names is the one the tree row selects  
**And** selection did not mutate anything — verify: `mcp query_mass_properties {doc:<handle>, object:"BoxHole"}` returns `volume` `15214.6` both before and after the selection  
**And** face naming agrees on hover — verify: hovering a face makes the status bar read `Preselected: <doc>.BoxHole.<FaceN>`, and the object segment of that string equals the MCP `name`  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the window states the identity, and the MCP report is judged against it — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-02-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-02-selected.png` and `$RUN_DIR/evidence/tc-13-02-after.png`. Read off the images which row is highlighted, what the status bar says, and what the property panel `Label` row reads. Confirm the highlighted row is `BoxHole`, the status bar shows the internal name, and the `Label` row shows the same label — then check the MCP `name` and `label` against what you read. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Do not save.

---

### TC-13-03: Visibility parity in BOTH states

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §1.1 (document handles), `integration-mcp-freecad.md` §6 (constructed-scene offscreen render, AA)

**Given** the hidden box fixture (Preconditions) is open — verify: `mcp document_open { path: "$RUN_DIR/evidence/box-hidden.FCStd" }` returns `OK`, and the tree lines of `mcp query_tree_summary {doc:<handle>}` is `- [FEATURE] Box`  

**When** the hidden state is recorded on both sides  
```bash
mcp query_tree_summary {doc:<handle>}
mcp query_screenshot {doc:<handle>}
```
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-03-hidden.png"}' | "$FCB_CUA" get_window_state
```
**And** visibility is toggled in the GUI: take a snapshot with its screenshot, find the `Box` row, select it with a foreground pixel click, then send `space` to the window (test-plan §6, "Tree row toggle")  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-03-rows.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"x":<Box row x>,"y":<Box row y>,"delivery_mode":"foreground"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"key":"space","delivery_mode":"foreground"}' | "$FCB_CUA" press_key
```
`Read` the PNG to find the `Box` row. Both calls report `effect:"unverifiable"`, and a `press_key` that
cannot reach its target still exits 0. Neither is the verdict. The selection is read with
`script_exec { doc: <handle>, code: "import FreeCADGui as G; result = [o.Name for o in G.Selection.getSelection()]" }`
(it must name `Box`), and the flip of the `Box` marker in the re-read below is the verdict. A token
click or a `press_key` with a tree item token does not select the row in the container.
**And** both sides are re-read  
```bash
mcp query_tree_summary {doc:<handle>}
mcp query_screenshot {doc:<handle>}
```
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-03-visible.png"}' | "$FCB_CUA" get_window_state
```

**Then** hidden agrees on both sides — verify: the first `query_tree_summary` tree text is `- [FEATURE] Box`, AND `$RUN_DIR/evidence/tc-13-03-hidden.png` shows an empty viewport with the tree eye icon struck through  
**And** the hidden default render is honest — verify: the first `query_screenshot` returns `render.empty_scene` true, `scene.rendered_objects` `[]`, and NO `resource_link`. This is correct behavior, not a render failure  
**And** visible agrees on both sides — verify: the second `query_tree_summary` tree text is `v [FEATURE] Box`, AND `$RUN_DIR/evidence/tc-13-03-visible.png` shows the box drawn in the viewport  
**And** the default render follows the live flag — verify: the second `query_screenshot` returns `scene.rendered_objects` equal to `["Box"]` with a non-null `resource_link`  
**And** an explicit include overrides the flag in EITHER state — verify: `mcp query_screenshot {doc:<handle>, view:{include:["Box"]}}` returns `rendered_objects: ["Box"]` and a PNG while the `Box` line starts `-`  
**And** the include render did not write the live flag — verify: after that render the `Box` line still starts `-`, the window still draws no box, and the render added no `*` modified marker: the title bar reads the same just before and just after the include render (the GUI toggle of this scenario already sets `*` on FreeCAD 26.3). The render reads `Visibility` and restores it (Story 10.4 D2)  
**And** the toggle changed no geometry — verify: `mcp query_mass_properties {doc:<handle>, object:"Box"}` returns `volume` `6000.0` in both states  
**And** *(visual)* the model is framed — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the pixels followed the flag in both directions — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-03-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-03-hidden.png` and `$RUN_DIR/evidence/tc-13-03-after.png` and say what each viewport contains. The hidden capture shows no solid, the after capture shows one box. A numeric flag flip with no pixel change is a parity defect. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
Restore `Box` to hidden with the same toggle route, confirm with `query_tree_summary`, then:
```bash
mcp document_close {doc:<handle>}
```
Do not save. The fixture ships with `Visibility=false` and must keep it.

---

### TC-13-04: Geometry parity — mass properties agree with the drawn shape

**Priority**: Critical
**Design Ref**: `verification-design.md` §5 (measured facts), `mcp-tools-design.md` §3.3

**Given** `box40-hole-r5` is open — verify: `mcp query_tree_summary {doc:<handle>}` names `BoxHole`  
**And** the render ladder is usable — verify: `mcp query_capabilities {}` returns `render` = `gui_constructed`  

**When** the measured facts are read  
```bash
mcp query_mass_properties {doc:<handle>, object:"BoxHole"}
mcp verify_shape {doc:<handle>, object:"BoxHole"}
```
**And** the object is rendered and `render.resource_link` copied to `$RUN_DIR/evidence/tc-13-04-mcp.png`  
```bash
mcp query_screenshot {doc:<handle>, view:{camera:"iso", include:["BoxHole"]}}
```
**And** the object is made visible in the GUI with Show All, the window camera is set to Isometric with its push button so it matches the render's `camera:"iso"`, the `Fit All` toolbar button is pressed, and the live viewport captured  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"element_token":"<Isometric push button token from this snapshot>"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"element_token":"<Fit All Button token from this snapshot>"}' | "$FCB_CUA" click
sleep 8   # the camera change animates; the measured settle time is under 8 s
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-04-viewport.png"}' | "$FCB_CUA" get_window_state
```
**And** both PNGs are read side by side  

**Then** volume matches the verified reference — verify: the mass-properties read returns `volume` `15214.6` mm3, within `rel: 0.001` of the `expected.yaml` analytic value  
**And** surface area matches — verify: the same read returns `area` `4957.08` mm2  
**And** the bounding box matches — verify: the same read returns `bbox` spanning 0 to 40 mm in x, 0 to 40 mm in y, and 0 to 10 mm in z  
**And** topology counts are exact — verify: the same read returns faces `7`, edges `15`, vertices `10`, solids `1`. These carry no tolerance  
**And** `com` is `null` and stays `null` — verify: the same read returns `com` null for `BoxHole`; a scenario asserting a number here is wrong  
**And** *(visual)* the proportion is confirmed — verify: read both PNGs. The object reads as a flat square plate, 40 by 40 by 10 mm, that is four times wider than it is tall. A cubic silhouette contradicts the `bbox` assertion and is a defect  
**And** *(visual)* the through hole is visible — verify: both PNGs show one circular hole passing through the plate, consistent with the genus-1 topology the counts assert. A solid plate with no hole means the numbers and the pixels disagree  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the window is the referent and the MCP render is judged against it — verify: fit FIRST, then take both captures so they share a camera: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-04-after.png"}' | "$FCB_CUA" get_window_state`, and the `query_screenshot` render already written to `$RUN_DIR/evidence/tc-13-04-mcp.png`. `Read` `$RUN_DIR/evidence/tc-13-04-after.png` first and describe the solid you see; then `Read` `$RUN_DIR/evidence/tc-13-04-mcp.png` and confirm the silhouette, hole position, and camera match; any extra or missing body is a defect, not a tolerance. Where they disagree the window wins, and the disagreement is recorded as a finding against the bridge in `$RUN_DIR/bugs.md`. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
Close without saving; the hidden flag on disk is unchanged:
```bash
mcp document_close {doc:<handle>}
```
Do not save.

---

### TC-13-05: Placement parity — query_placement agrees with the property panel

**Priority**: High
**Design Ref**: `mcp-tools-design.md` §3.2 (query_placement), `data-contracts-design.md` §9 (Quantity)

**Given** `box40-hole-r5` is open — verify: `mcp query_tree_summary {doc:<handle>}` names `BoxHole`  
**And** the property panel is visible in the GUI — verify: a snapshot lists a `Placement` row and a `Label` row in the bottom-left Data tab  

**When** the MCP placement is read  
```bash
mcp query_placement {doc:<handle>, object:"BoxHole"}
```
Record position, axis, and angle, each with its `unit`.
**And** the object is selected in the GUI so the property panel populates: select the row with a foreground pixel click (test-plan §6, "Tree row toggle")  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-rows.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"x":<BoxHole row x>,"y":<BoxHole row y>,"delivery_mode":"foreground"}' | "$FCB_CUA" click
```
**And** the window is re-snapshotted and the `Base` group in the property panel read  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-05-props.png"}' | "$FCB_CUA" get_window_state
```
The `Placement` row renders as `[(<axis x> <axis y> <axis z>); <angle>°; (<position>...`, for
example `[(0.00 0.00 1.00); 0.00°; (0.0...`.

**Then** the rotation axis agrees — verify: the axis vector from the MCP read equals the first bracketed triple in the `Placement` row  
**And** the angle agrees — verify: the MCP read reports the angle with `unit` `deg`, and its value equals the degrees shown in the `Placement` row  
**And** the position agrees — verify: the MCP position equals the position triple in the `Placement` row; the GUI row truncates, so read the full value by expanding the `Placement` row in the panel  
**And** units are typed on the wire — verify: every length in the MCP read is a `{value, unit}` object with `unit` `mm`, and every angle uses `deg`. A bare number is a contract defect  
**And** placement is consistent with the bounding box — verify: the origin reported by the MCP read agrees with the `bbox` from `mcp query_mass_properties {doc:<handle>, object:"BoxHole"}`, which spans 0 to 40 mm in x and y  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the property panel is the referent for the placement — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-05-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-05-props.png` and `$RUN_DIR/evidence/tc-13-05-after.png` and read the `Placement` and `Label` row values straight off the images. Confirm those are the rows the assertions above used, then check the MCP numbers against the values you read. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Do not save.

---

### TC-13-06: Render parity — the MCP render matches the live viewport

**Priority**: Critical
**Design Ref**: `integration-mcp-freecad.md` §6 (constructed-scene offscreen render, AA)

**Given** `box40-hole-r5` is open and `BoxHole` has been made visible with Show All — verify: the tree lines of `mcp query_tree_summary {doc:<handle>}` has a `BoxHole` line starting `v `  
**And** the geometry is known — verify: `mcp query_mass_properties {doc:<handle>, object:"BoxHole"}` returns `volume` `15214.6` and the 40 x 40 x 10 mm `bbox`  

**When** a shared camera is set through the toolbar, not a keystroke: re-snapshot, then press the `Isometric` push button by its token (the named views are push buttons labelled `1 Front`, `2 Top`, `3 Right`, `4 Rear`, `5 Bottom`, `6 Left` and `Isometric`)  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"element_token":"<Isometric push button token from this snapshot>"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-06-menu.png"}' | "$FCB_CUA" get_window_state
```
A viewport `press_key` does not land. A token click on the `Standard Views` button opens a popup that is
not enumerable, so do not use it: the push buttons and the `Isometric` menu leaf (test-plan §6,
"Menu route") set the camera (measured, `C1-standard-view-buttons.txt`). The camera is read back with
`script_exec { doc: <handle>, code: "import FreeCADGui as G; result = G.ActiveDocument.ActiveView.getCameraOrientation().Q" }`.
**And** the object is framed with the `Fit All` toolbar button  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"element_token":"<Fit All Button token from this snapshot>"}' | "$FCB_CUA" click
```
**And** the MCP render is captured and `render.resource_link` copied to `$RUN_DIR/evidence/tc-13-06-mcp.png`  
```bash
mcp query_screenshot {doc:<handle>, view:{camera:"iso", include:["BoxHole"]}}
```
**And** the live viewport is captured and both PNGs read side by side  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-06-viewport.png"}' | "$FCB_CUA" get_window_state
```

**Then** the MCP render names the object — verify: the render returns `scene.rendered_objects` containing `BoxHole` and a non-null `render.resource_link`  
**And** the render did not touch the document — verify: `mcp query_mass_properties {doc:<handle>, object:"BoxHole"}` returns the same volume after the render as before it, and `mcp verify_recompute {doc:<handle>}` returns `OK` with `subject.failing_objects` empty  
**And** *(visual)* the silhouette is the same — verify: read both PNGs. The plate outline and the through hole appear in the same relative position in each  
**And** *(visual)* the camera is the same — verify: the number of visible faces and the up direction agree between the two images. An axis flip is a defect, recorded exactly  
**And** *(visual)* the proportions match the geometry — verify: both images read as a flat 40 x 40 x 10 mm plate, consistent with the `bbox` in the Given, not as a cube  
**And** *(visual)* there is no extra or missing geometry — verify: nothing visible in `$RUN_DIR/evidence/tc-13-06-viewport.png` is absent from `$RUN_DIR/evidence/tc-13-06-mcp.png`, and no `PartDesign::Body`, `Sketcher::SketchObject`, or `App::Origin` child leaked into the render  
**And** *(visual)* every visible face of the render is inside the AD-34 tone band — verify: in `$RUN_DIR/evidence/tc-13-06-mcp.png` no face is black or white, and each face is separable from the background (AD-34: mean interior tone at least 24/255 from the background on one channel, and within `[20, 235]` on every channel). The render's face shading is NOT compared with the viewport: the MCP render is a constructed scene whose lighting rig is set by the tone band, not by viewport match (sprint-change-proposal-2026-10-04 decision 4; `integration-mcp-freecad.md` lighting rig, headlight intensity 0.80). A different tone order between the two images is not a defect  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the fitted window is the referent and the render is judged against it — verify: fit FIRST, then take both captures so they share a camera: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-06-after.png"}' | "$FCB_CUA" get_window_state`, and the `query_screenshot` render at `$RUN_DIR/evidence/tc-13-06-mcp.png`. `Read` `$RUN_DIR/evidence/tc-13-06-after.png` first and describe what is on screen; then `Read` `$RUN_DIR/evidence/tc-13-06-mcp.png` and confirm the same plate with the same hole at a comparable framing and orientation. Where they disagree the window wins, and the disagreement is recorded as a finding against the bridge in `$RUN_DIR/bugs.md`. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
Close without saving; the hidden flag on disk is unchanged:
```bash
mcp document_close {doc:<handle>}
```
Do not save.

---

### TC-13-07: Error-state parity — a broken object is reported by both sides

**Priority**: High
**Design Ref**: `mcp-tools-design.md` §3.2 (query_object), `verification-design.md` §6.3 (failing-object reporting)

No fault-injection fixture carries a FreeCAD error state: their defects are geometric, on valid
static `Part::Feature` objects. So the broken object is built here. `script_exec` writes an invalid
pad length; its bracket recompute leaves the pad in an error state that both FreeCAD and the bridge
must report. The document is closed without saving.

**Given** a scratch document with a padded body is open, built over MCP — verify: `mcp document_create {label:"TC13Err"}`, `feature_body_create`, `sketch_create` on XY, `sketch_add_geometry` with a fully constrained 30 x 20 mm rectangle, and `feature_pad` with `length:{value:5, unit:"mm"}` each return `OK`  
**And** the clean control is recorded first — verify: `mcp query_object {doc:<handle>, object:"Pad"}` returns a null `error`, `mcp verify_recompute {doc:<handle>}` returns `OK` with `subject.failing_objects` empty, and a tree snapshot shows no marker on the `Pad` row  
**And** the pad is broken through `script_exec` — verify: the call below returns `RECOMPUTE_ERROR` with `structured_content.new_errors` `["Pad"]`, the change is kept, and its `value_repr` names an error state (`Invalid` or `Error`)  
```bash
mcp script_exec {doc:<handle>, code:"doc.getObject('Pad').Length = 0\ndoc.recompute()\nresult = doc.getObject('Pad').State"}
```

**When** the MCP error surface is read  
```bash
mcp query_object {doc:<handle>, object:"Pad"}
mcp verify_recompute {doc:<handle>}
mcp query_tree_summary {doc:<handle>, depth:2}
```
**And** the GUI Model tree is snapshotted and the tree error marker on the object row looked for. Expand `Body` first: a collapsed parent hides its children (see TC-13-10).  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-07-tree.png"}' | "$FCB_CUA" get_window_state
```
**And** the object row is selected and the window re-snapshotted to read the status bar  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-rows.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"x":<Pad row x>,"y":<Pad row y>,"delivery_mode":"foreground"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-07-status.png"}' | "$FCB_CUA" get_window_state
```

**Then** MCP reports the fault — verify: `query_object` returns a non-null `error` for `Pad`, AND `verify_recompute` returns `RECOMPUTE_ERROR` with `Pad` in `subject.failing_objects`  
**And** the tree text marks it — verify: the `query_tree_summary` `Pad` line ends with a `!<status>` marker  
**And** the GUI marks the same object — verify: read `$RUN_DIR/evidence/tc-13-07-tree.png` and confirm the `Pad` row carries the FreeCAD error marker  
**And** the status bar does not claim validity — verify: `$RUN_DIR/evidence/tc-13-07-status.png` does NOT read `Valid, Internal name: Pad`. A `Valid` status bar alongside a non-null MCP `error` is a parity defect and is recorded as such  
**And** both sides name the SAME object — verify: the object named by the MCP reads is the object whose row carries the marker in the tree snapshot; a mismatch is the finding  
**And** the clean control separates detection from rejection — verify: the reads in the Given, taken before the break, show no MCP error and no GUI marker. Without this, a verifier that fails everything scores the same as a correct one  
**And** *(visual)* the model is framed — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test  
**And** *(visual)* the window is the referent for the fault — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-07-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` the PNG and name, from the image alone, which row carries the FreeCAD error marker and what the status bar for that row reads. Confirm the marked row is the object MCP named and that the status bar does not read `Valid,`. FreeCAD keeps the last valid shape on a failed recompute, so the 3D view may still draw the 5 mm plate; the marker, not the shape, is the evidence here. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Do not save. `TC13Err` is a scratch document.

---

### TC-13-08: document_create via MCP appears as a new GUI tab and tree root

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §1.1 (document handles), `integration-mcp-freecad.md` §3 (GUI mode, addon lifecycle)

**Given** the GUI document set is recorded before the call — verify: `mcp document_list {}` returns the current entries, and a snapshot records the current tab and tree rows  
**And** a golden model is open so the closing visual has a subject — verify: `mcp document_open {path:"$PROJECT_ROOT/benchmarks/g0/golden-models/box-10-20-30.FCStd"}` returns `OK`; record the handle as `<goldenHandle>`  

**When** the GUI is snapshotted first, so the before state is evidence and not memory  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-08-before.png"}' | "$FCB_CUA" get_window_state
```
**And** the document is created through MCP  
```bash
mcp document_create {label:"TC13Parity"}
```
**And** the GUI is re-snapshotted  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-08-after-create.png"}' | "$FCB_CUA" get_window_state
```
**And** both sides are read  
```bash
mcp document_list {}
mcp query_tree_summary {doc:<newHandle>}
```

**Then** MCP returns a handle — verify: `document_create` returns `OK` with a document handle  
**And** the GUI gained a tree root — verify: the post-create `TreeItem` set contains a row labelled `TC13Parity` that is absent from the before set  
**And** the GUI gained a tab — verify: the post-create snapshot lists a document tab for `TC13Parity` that the before snapshot did not have  
**And** `document_list` includes it — verify: `document_list` returns an entry whose handle equals the created handle and whose label is `TC13Parity`  
**And** the new document is empty on both sides — verify: `query_tree_summary` returns no shape-bearing node, and the new GUI tree root has no child object rows  
**And** no other document was disturbed — verify: every handle recorded in the Given still returns `OK` from `mcp query_tree_summary`  
**And** the fit refuses a document the viewport is not showing — verify: `mcp view_fit_viewport { doc: "<goldenHandle>" }` returns `INVALID_INPUT` with a message that starts `the live viewport is showing 'TC13Parity', not the targeted '<golden Name>'` (AD-29: the new document's view is the active one; `view_fit.py:357`). The camera did not move  
**And** *(visual)* the model is framed — verify: `TC13Parity` is empty, so frame the active view through the GUI with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the MCP-created document reached the human's screen — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-08-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-08-before.png` and `$RUN_DIR/evidence/tc-13-08-after.png` and confirm `TC13Parity` is visible in the Model panel and the tab bar in the after image and absent in the before image. `document_create` returning `OK` is the claim; the new tab and tree root in the picture are the evidence. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<newHandle>}
mcp document_close {doc:<goldenHandle>}
```
Do not save. `TC13Parity` is a scratch document and no `.FCStd` for it is committed.

---

### TC-13-09: document_open via MCP appears in the GUI tree and tab bar

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §1.1 (document_open), §3.2 (query_tree_summary)

**Given** `box-10-20-30` is NOT already open — verify: `mcp document_list {}` returns no entry for it  

**When** the GUI is snapshotted before  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-09-before.png"}' | "$FCB_CUA" get_window_state
```
**And** the golden model is opened through MCP with an ABSOLUTE path  
```bash
mcp document_open {path:"$PROJECT_ROOT/benchmarks/g0/golden-models/box-10-20-30.FCStd"}
```
**And** the GUI is re-snapshotted  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-09-after-open.png"}' | "$FCB_CUA" get_window_state
```
**And** the MCP side is read  
```bash
mcp query_tree_summary {doc:<handle>}
mcp query_mass_properties {doc:<handle>, object:"Box"}
```

**Then** the open succeeded — verify: `document_open` returns `OK` with a handle  
**And** a relative path would have failed — verify: `mcp document_open {path:"benchmarks/g0/golden-models/box-10-20-30.FCStd"}` — the bare relative form, with no `$PROJECT_ROOT` prefix — returns `INVALID_INPUT`, because a relative path resolves against `/home/cua`  
**And** the GUI gained the tree root — verify: the post-open `TreeItem` set contains a row for the `box-10-20-30` document that the before set did not have  
**And** the GUI gained the object row — verify: the post-open `TreeItem` set contains a row labelled `Box`, matching the node in `query_tree_summary`  
**And** the geometry agrees immediately — verify: `query_mass_properties` returns `volume` `6000.0`, `bbox` 0 to 10 by 0 to 20 by 0 to 30 mm, `com` `(5, 10, 15)`, faces `6`, edges `12`, vertices `8`, solids `1`  
**And** the shipped visibility flag survived the open — verify: the `query_tree_summary` `Box` line starts `v ` (the golden stores `Visibility` `true`, which FreeCAD 26.3 honours), and the GUI tree eye icon is open and the box is drawn in `$RUN_DIR/evidence/tc-13-09-after-open.png`  
**And** the fit frames the opened box — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`: on FreeCAD 26.3 the golden opens visible, because 26.3 honours the stored `Visibility` `true` (on 1.1.x it opened hidden and the fit returned `view_fit.nothing_to_frame`; the hidden case is TC-13-03). Do not run Show All  
**And** *(visual)* the MCP-opened document reached the human's screen — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-09-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` the PNG and confirm the tab bar and Model panel show the opened document. The viewport shows the whole box, framed. `document_open` returning a handle is the claim; the document visible in the tab bar is the evidence. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Do not save.

---

### TC-13-10: A feature_pad via MCP appears in the GUI tree and viewport

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §3.7 (`feature_pad`), `verification-design.md` §1 (mutation protocol, AD-5)

**Given** a scratch document with a Body and a padded-ready profile is open — verify: `mcp document_create {label:"TC13Pad"}` returns a handle; `mcp feature_body_create {doc:<handle>, name:"Body", confirm:{preview_id:"<token>"}}` returns `OK`; a sketch on the XY plane holds a fully constrained, closed 30 x 20 mm rectangle (`sketch_create`, then `sketch_add_geometry` with its constraints in the same call)  
**And** the tree row set before the pad is recorded — verify: a snapshot's `TreeItem` labels are written down  

**When** the window camera is set to Isometric with its push button and framed with the `Fit All` toolbar button, so the thickness of the pad reads in both captures  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"element_token":"<Isometric push button token from this snapshot>"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"element_token":"<Fit All Button token from this snapshot>"}' | "$FCB_CUA" click
sleep 8   # the camera change animates; the measured settle time is under 8 s
```
**And** the GUI is snapshotted before the mutation  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-10-before.png"}' | "$FCB_CUA" get_window_state
```
**And** a preview token is taken, then the pad is issued through MCP  
```bash
mcp preview_dry_run {doc:<handle>, operation:{tool:"feature_pad", args:{body:"Body", profile:"<Sketch>", name:"Pad", length:{value:5, unit:"mm"}}}}
mcp feature_pad {doc:<handle>, body:"Body", profile:"<Sketch>", name:"Pad", length:{value:5, unit:"mm"}, confirm:{preview_id:"<token>"}}
```
**And** the window is re-snapshotted, then the `Fit All` toolbar button pressed so the viewport frames the new solid  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"element_token":"<Fit All Button token from this snapshot>"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-10-after-pad.png"}' | "$FCB_CUA" get_window_state
```
**And** the live viewport is captured and the MCP side read  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-10-viewport.png"}' | "$FCB_CUA" get_window_state
```
```bash
mcp query_tree_summary {doc:<handle>, depth:2}
mcp query_mass_properties {doc:<handle>, object:"Pad"}
```

**Then** the mutation succeeded — verify: `feature_pad` returns `OK` with a mutation block whose `rolled_back` is false  
**And** MCP shows the new node — verify: `query_tree_summary` names `Pad`  
**And** the GUI tree shows the SAME new node — verify: the post-pad `TreeItem` set contains a row labelled `Pad` that the before set did not have.  

  > **Expand `Body` first — a collapsed parent hides its children from the UIA tree.** Verified
  > 2026-09-12: immediately after the pad the flat `TreeItem` set was still
  > `['TC13Pad', 'Body']`, because `Pad` is nested under `Body` and that node was collapsed. The
  > row only appeared — `['TC13Pad', 'Body', 'Origin', 'Pad']` — after expanding. **Absence from
  > the flat list is NOT a parity defect until the parent has been expanded.** The
  > `click({action:"expand"})` on the `Body` token did not land; a foreground pixel click on the
  > row's disclosure arrow (roughly `x = 21` at the row's `y`) did.
**And** the solid matches the pad length — verify: `query_mass_properties` returns a `bbox` whose z extent is 5 mm, matching the `length` sent, and the viewport solid reads as that thickness  
**And** the `Fit All` button exists because a document is open — verify: the button was found in the post-pad snapshot with label exactly `Fit All`. If it is absent, the document is not open and that is the precondition failing, not a defect  
**And** units were typed — verify: `length` was sent as `{value:5, unit:"mm"}`; a bare number is a schema reject, since the length unit enum admits only `mm`  
**And** *(visual)* the model is framed — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the MCP mutation reached the human's viewport — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-10-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-10-before.png` and `$RUN_DIR/evidence/tc-13-10-after.png` and say what each viewport contains. A solid is drawn where the before capture showed only the sketch. `feature_pad` returning `OK` is the claim; the pad visible in the viewport is the evidence. Do not pass on the tree row alone. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Run the close only when TC-13-11 does not run next: TC-13-11 and TC-13-12 reuse `TC13Pad`. Do not
save. `TC13Pad` is a scratch document built by the test.

---

### TC-13-11: feature_set_parameters via MCP changes the value shown in the GUI property panel

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §3.7 (`feature_set_parameters`), `verification-design.md` §1 (mutation protocol)

The golden `Box` is a static `Part::Feature` with no `Length` property, so the subject is the
parametric `Pad` of `TC13Pad`.

**Given** `TC13Pad` from TC-13-10 is open with its 5 mm `Pad`, or is rebuilt with the TC-13-10 Given and pad call — verify: `mcp query_mass_properties {doc:<handle>, object:"Pad"}` returns `volume` `3000.0` (30 x 20 x 5)  
**And** `Pad` is selected in the GUI so the property panel shows its `Length` row — verify: a snapshot lists a `Length` row reading `5.00 mm`. A UIA click on the `Pad` tree row may only activate the document; a background window-targeted click on the solid in the viewport selects it  

**When** the property panel is snapshotted before the change  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-11-before.png"}' | "$FCB_CUA" get_window_state
```
**And** the driving parameter is changed through MCP  
```bash
mcp preview_dry_run {doc:<handle>, operation:{tool:"feature_set_parameters", args:{feature:"Pad", parameters:{Length:{value:12, unit:"mm"}}}}}
mcp feature_set_parameters {doc:<handle>, feature:"Pad", parameters:{Length:{value:12, unit:"mm"}}, confirm:{preview_id:"<token>"}}
```
**And** `Pad` is selected again (the mutation clears the selection), and the property panel is re-snapshotted  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-11-after-change.png"}' | "$FCB_CUA" get_window_state
```
**And** the MCP side is read  
```bash
mcp query_mass_properties {doc:<handle>, object:"Pad"}
mcp verify_recompute {doc:<handle>}
```

**Then** the mutation succeeded — verify: `feature_set_parameters` returns `OK` with `rolled_back` false  
**And** the GUI property panel shows the new value — verify: the `Length` row in the post-change snapshot reads `12.00 mm`, where the before snapshot read `5.00 mm`  
**And** MCP geometry follows the change — verify: `query_mass_properties` returns `volume` `7200.0` (30 x 20 x 12), not `3000.0`, and a `bbox` z extent of 12 mm  
**And** the two sides agree on the driving value — verify: the number in the GUI `Length` row equals the value in the MCP `parameters` argument that was accepted  
**And** the confirm gate was honored — verify: this Then needs the confirm gate on. With the default posture (auto-approve on) record the posture and mark the Then not applicable. With FreeCAD launched with `FREECAD_BUDDY_AUTO_APPROVE=0`, repeating `feature_set_parameters` WITHOUT `confirm` returns the refusal `this mutation requires a confirm; call preview_dry_run and pass the preview_id it returns as confirm.preview_id`  
**And** the recompute state agrees — verify: `verify_recompute` returns `OK` with `subject.failing_objects` empty, and the GUI tree in `$RUN_DIR/evidence/tc-13-11-after-change.png` shows no error or touched marker  
**And** *(visual)* the model is framed — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test  
**And** *(visual)* the MCP parameter change reached the human's screen — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-11-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-11-before.png` and `$RUN_DIR/evidence/tc-13-11-after-change.png` and read the `Length` row value off each image. Confirm it changed from `5.00 mm` to `12.00 mm`, and that the after image shows a visibly taller block. `feature_set_parameters` returning `OK` is the claim; the changed row in the picture is the evidence. An unchanged panel with a successful MCP call is a parity defect. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
Keep `TC13Pad` open for TC-13-12. When TC-13-12 does not run next:
```bash
mcp document_close {doc:<handle>}
```
Do not save. `TC13Pad` is a scratch document built by the test.

---

### TC-13-12: document_undo via MCP reverts the GUI tree and viewport

**Priority**: Critical
**Design Ref**: `verification-design.md` §1 (undo is refused, never silently no-op), `mcp-tools-design.md` §1.1 (document handles)

**Given** a document carrying one MCP mutation is open — reuse the TC-13-11 state — verify: `mcp query_mass_properties {doc:<handle>, object:"Pad"}` returns `volume` `7200.0` after the `Length` change  
**And** the GUI shows that mutated state — verify: a snapshot's `Length` property row reads `12.00 mm` with `Pad` selected  

**When** the GUI is snapshotted in its mutated state and the viewport captured  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-12-before-undo.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-12-mutated.png"}' | "$FCB_CUA" get_window_state
```
**And** the undo is issued through MCP  
```bash
mcp document_undo {doc:<handle>}
```
**And** `Pad` is selected again, then the window is re-snapshotted and the viewport captured again  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-12-after-undo.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-12-reverted.png"}' | "$FCB_CUA" get_window_state
```
**And** the MCP side is read  
```bash
mcp query_mass_properties {doc:<handle>, object:"Pad"}
mcp query_tree_summary {doc:<handle>, depth:2}
```

**Then** the undo succeeded — verify: `document_undo` returns `OK` with a text that names `buddy: set parameters on Pad`, not a silent no-op  
**And** MCP geometry reverted — verify: `query_mass_properties` returns `volume` `3000.0` and a `bbox` z extent of 0 to 5 mm  
**And** the GUI property panel reverted — verify: the `Length` row in the post-undo snapshot reads `5.00 mm` again, where the pre-undo snapshot read `12.00 mm`  
**And** the tree survived — verify: `query_tree_summary` names `Body`, `Pad` and `Sketch` with the same node set as before the mutation, and the GUI `TreeItem` set matches it  
**And** both sides agree the document is clean — verify: `mcp verify_recompute {doc:<handle>}` returns `OK` with `subject.failing_objects` empty, and the GUI tree in `$RUN_DIR/evidence/tc-13-12-after-undo.png` shows no touched or error marker  
**And** *(visual)* the model is framed — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test  
**And** *(visual)* the undo reached the human's viewport — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-12-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-12-mutated.png` and `$RUN_DIR/evidence/tc-13-12-after.png` and compare the height of the solid in each. The solid is visibly thinner after the undo (5 mm, not 12 mm). `document_undo` returning `OK` is the claim; the thinner solid in the picture is the evidence. A reverted number with an unchanged viewport is a parity defect. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Do not save.

---

### TC-13-13: document_close via MCP removes the GUI tab and tree root

**Priority**: High
**Design Ref**: `mcp-tools-design.md` §1.1 (handle release), `data-contracts-design.md` §9 (closed status set)

**Given** two documents are open — verify: `mcp document_list {}` returns two entries and both handles read `OK` from `mcp query_tree_summary`  

**When** the GUI is snapshotted with both documents present  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-13-before.png"}' | "$FCB_CUA" get_window_state
```
**And** document A is closed through MCP  
```bash
mcp document_close {doc:<handleA>}
```
**And** the GUI is re-snapshotted  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-13-after-close.png"}' | "$FCB_CUA" get_window_state
```
**And** both sides are read  
```bash
mcp document_list {}
mcp query_tree_summary {doc:<handleA>}
mcp query_tree_summary {doc:<handleB>}
```

**Then** the close succeeded — verify: `document_close` returns `OK`  
**And** the GUI tree root is gone — verify: the document A row is present in the before `TreeItem` set and ABSENT from the post-close set  
**And** the GUI tab is gone — verify: `Read` `$RUN_DIR/evidence/tc-13-13-after-close.png` and confirm the tab bar has no tab for document A. `verify_state` with `exists:false` is refused by the driver (snapshots are not exhaustive), so the PNG is the judgement  
**And** `document_list` agrees with the GUI — verify: `document_list` returns one entry, and its handle is `<handleB>`  
**And** the stale handle refuses cleanly — verify: `query_tree_summary {doc:<handleA>}` returns `INVALID_INPUT`, not `WORKER_CRASHED` and not `OK` with empty data  
**And** document B is untouched on both sides — verify: `query_tree_summary {doc:<handleB>}` returns `OK`, and its tree root is still present in `$RUN_DIR/evidence/tc-13-13-after-close.png`  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handleB>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the MCP close reached the human's screen — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-13-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-13-before.png` and `$RUN_DIR/evidence/tc-13-13-after.png` and list the tabs and tree roots you can see in each. Document A is in the tab bar and Model panel in the before image and absent in the after image, and document B's tree root is still shown. `document_close` returning `OK` is the claim; the missing tab in the picture is the evidence. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handleB>}
```
Do not save either document.

---

### TC-13-14: A GUI visibility toggle is observed by MCP

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §3.2 (tree text `v`/`-` marker), `integration-mcp-freecad.md` §3 (GUI mode, addon lifecycle)

**Given** the hidden box fixture (Preconditions) is open — verify: `mcp document_open { path: "$RUN_DIR/evidence/box-hidden.FCStd" }` returns `OK`, and the tree lines of `mcp query_tree_summary {doc:<handle>}` is `- [FEATURE] Box`  
**And** the FreeCAD Model tree is exposed in the accessibility tree — verify: a snapshot lists a `Tree` role element  

**When** the MCP state is recorded before any GUI action  
```bash
mcp query_tree_summary {doc:<handle>}
```
**And** the `Box` row is selected with a foreground pixel click (test-plan §6, "Tree row toggle")  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-rows.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"x":<Box row x>,"y":<Box row y>,"delivery_mode":"foreground"}' | "$FCB_CUA" click
```
**And** the `Box` row is selected again with a foreground pixel click, then `space` is sent to the window  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"x":<Box row x>,"y":<Box row y>,"delivery_mode":"foreground"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"key":"space","delivery_mode":"foreground"}' | "$FCB_CUA" press_key
```
A click on the inline rename editor instead of the row would make `space` edit the Label instead of
the visibility flag, see TC-13-15; read the selection first, as above.
**And** MCP is read, which is the only verdict  
```bash
mcp query_tree_summary {doc:<handle>}
```
If the `Box` marker did not flip, read the selection and repeat the click and the `space` once
and read MCP again. Record every attempt.

**Then** MCP sees the flip — verify: the post-toggle tree text is `v [FEATURE] Box`, where the pre-toggle read was `- [FEATURE] Box`  
**And** only the marker changed — verify: apart from the first character, the post-toggle line equals the pre-toggle line  
**And** `unverifiable` was not treated as a verdict — verify: the `press_key` result is recorded verbatim, including `effect` and any `escalation`, and the pass or fail came from the MCP re-read only. This route is confirmed to report `effect:"unverifiable"` with `escalation:{reason:"delivery_failed", target:"foreground"}` and still land  
**And** no geometry changed — verify: `mcp query_mass_properties {doc:<handle>, object:"Box"}` returns `volume` `6000.0` before and after; visibility is a view flag  
**And** the label was NOT edited — verify: the post-toggle `Box` line carries no quoted `"<Label>"`, so the Label still equals the Name `Box` and holds no space. If the label changed, the keystroke hit the rename editor and the toggle did not happen; undo with `Ctrl+Z` and re-run the `space` action from a fresh snapshot  
**And** MCP read the live flag, not a cache — verify: the post-toggle result differs from the pre-toggle result with no MCP mutation call between them  
**And** *(visual)* the model is framed — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the GUI toggle is the ground truth and the MCP flag is judged against it — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-14-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` the PNG and state, from the image alone, whether the box is drawn in the viewport. The GUI action and this window are the ground truth; only after reading the image, check that the `v`/`-` marker on the MCP `Box` line agrees with what you saw. A window showing the box while the MCP line still starts `-` is a finding against the bridge, recorded in `$RUN_DIR/bugs.md`. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
Restore `Box` to hidden through the same route, confirm with `query_tree_summary`, then:
```bash
mcp document_close {doc:<handle>}
```
Do not save. The fixture ships with `Visibility=false`.

---

### TC-13-15: A GUI label rename is observed by MCP

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §1.1 (label handling), `data-contracts-design.md` §9 (UTF-8 on the wire)

**Given** `box40-hole-r5` is open — verify: `mcp query_tree_summary {doc:<handle>}` has the line `- [FEATURE] BoxHole` with no quoted label, so the Label equals the Name (`tree_text.py:65`)  
**And** the token-shift hazard in Prerequisites Rule 2 has been read  

**When** the label is recorded on both sides  
```bash
mcp query_tree_summary {doc:<handle>}
mcp query_object {doc:<handle>, object:"BoxHole"}
```
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-15-before.png"}' | "$FCB_CUA" get_window_state
```
**And** the inline rename editor is opened on the `BoxHole` row: select it with a foreground pixel click (test-plan §6, "Tree row toggle"), then press `F2` at window level  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-rows.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"x":<BoxHole row x>,"y":<BoxHole row y>,"delivery_mode":"foreground"}' | "$FCB_CUA" click
echo '{"pid":<PID>,"window_id":<WID>,"key":"f2","delivery_mode":"foreground"}' | "$FCB_CUA" press_key
```
**And** the inline editor's whole text is replaced and committed with `enter`: the editor has no element in the container tree, so everything goes to the window  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-15-editing.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"keys":["ctrl","a"],"delivery_mode":"foreground"}' | "$FCB_CUA" hotkey
echo '{"pid":<PID>,"window_id":<WID>,"text":"BoxHoleRenamed","delivery_mode":"foreground"}' | "$FCB_CUA" type_text
echo '{"pid":<PID>,"window_id":<WID>,"key":"Return","delivery_mode":"foreground"}' | "$FCB_CUA" press_key
```
`ctrl+a` selects the whole label first, so `type_text` replaces it instead of appending. `type_text`
reports `delivery_failed` yet the text lands; the new `Label` read over MCP is the verdict.
**And** the MCP side is read, then reverted with `Ctrl+Z` and read again  
```bash
mcp query_tree_summary {doc:<handle>}
```
```bash
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"keys":["ctrl","z"],"delivery_mode":"foreground"}' | "$FCB_CUA" hotkey
```
```bash
mcp query_tree_summary {doc:<handle>}
```

**Then** MCP sees the new label — verify: the first post-rename `query_tree_summary` has the line `- [FEATURE] BoxHole "BoxHoleRenamed"`  
**And** the internal name did NOT change — verify: `mcp query_object {doc:<handle>, object:"BoxHole"}` still resolves and returns `name` `BoxHole`. A rename changes the Label, never the internal name, and the GUI status bar still reads `Valid, Internal name: BoxHole`  
**And** the GUI shows the new label — verify: a fresh snapshot's `TreeItem` set contains a row labelled `BoxHoleRenamed` and no row labelled `BoxHole`  
**And** `Ctrl+Z` reverts on both sides — verify: the second post-rename `query_tree_summary` has the line `- [FEATURE] BoxHole` again, with no quoted label, and a fresh snapshot's `TreeItem` row reads `BoxHole`  
**And** MCP catches an ACCIDENTAL rename too — verify: this is the real incident this scenario is built from. On 2026-09-12 a `space` keystroke aimed at a tree row landed in the inline rename editor at the adjacent token, and `query_tree_summary` immediately reported `label: " "`. Reproduce it deliberately: send `space` to the rename editor token, read `query_tree_summary`, confirm the line is `- [FEATURE] BoxHole ""` (a whitespace-only Label prints as an empty quoted string, `tree_text.py:65-68`), then `Ctrl+Z` with `delivery_mode:"foreground"` and confirm the quoted label is gone  
**And** a value readback from the editor is NOT proof — verify: the pass comes from `query_tree_summary` after the `enter` commit, not from the editor echoing its own value. An editor that shows the new text while MCP still reports the old label is the parity defect this assertion exists to catch  
**And** no geometry changed — verify: `mcp query_mass_properties {doc:<handle>, object:"BoxHole"}` returns `volume` `15214.6` throughout  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the GUI rename is the ground truth and the MCP read is judged against it — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-15-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-15-before.png`, `$RUN_DIR/evidence/tc-13-15-editing.png`, and `$RUN_DIR/evidence/tc-13-15-after.png`. The editing image shows the inline editor open on the row. Read the tree row label off the after image; only then check that `query_tree_summary` reports that same label. A rename claimed without the editor ever opening is not proven, and a window label that MCP does not match is a finding against the bridge, recorded in `$RUN_DIR/bugs.md`. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
Confirm the `BoxHole` line carries no quoted label with `mcp query_tree_summary {doc:<handle>}`, then:
```bash
mcp document_close {doc:<handle>}
```
Do not save. A saved rename would corrupt the committed golden model.

---

### TC-13-16: A GUI-opened document is seen by MCP and gets a handle

**Priority**: Critical
**Design Ref**: `mcp-tools-design.md` §1.1 (document_list adoption), `data-contracts-design.md` §9 (AD-20)

The `Open…` toolbar button and File > Open raise a modal file dialog, and a modal dialog is never
opened through a menu press or an element click (Rule 4). The GUI open therefore uses the non-modal
Start page route: a **Recent Files** entry on the `Start` tab, which stays available while other
documents are open.

**Given** `cylinder-r5-h20` is NOT open — verify: `mcp document_list {}` returns no entry for it  
**And** at least one other document is already open over MCP, so an existing handle can be checked afterwards — verify: `mcp document_list {}` returns at least one entry; record every handle  
**And** `cylinder-r5-h20.FCStd` is listed under **Recent Files** on the `Start` tab — verify: a snapshot of the `Start` tab shows its entry; record the entry's pixel position. If it is not listed, put it there once before the run: quit FreeCAD with the `Exit` leaf (test-plan §6, "Menu route"), launch it with the file path as its argument (`docker exec -u cua fcb-desktop fcb-freecad start <file>`), close that document with File > Close, then reopen the other document of the Given over MCP  

**When** the MCP document set is recorded before  
```bash
mcp document_list {}
```
**And** the `Start` tab is activated and the `cylinder-r5-h20` entry is double-clicked. A UIA click on the entry token may do nothing; a background window-targeted double-click at its pixel position opens it.  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-16-start.png"}' | "$FCB_CUA" get_window_state
echo '{"pid":<PID>,"window_id":<WID>,"x":<entry x>,"y":<entry y>,"count":2}' | "$FCB_CUA" click
echo '{"pid":<PID>}' | "$FCB_CUA" list_windows
```
**And** the MCP side is read  
```bash
mcp document_list {}
mcp query_tree_summary {doc:<newHandle>}
mcp query_mass_properties {doc:<newHandle>, object:"<Object>"}
```

**Then** the GUI opened it — verify: a fresh snapshot's `TreeItem` set contains a row for the `cylinder-r5-h20` document that the before state did not have. Read `$RUN_DIR/evidence/tc-13-16-start.png` to confirm the entry that was driven, and confirm from `list_windows` that no dialog window opened  
**And** MCP adopted it — verify: the post-open `document_list` returns one more entry than the before read, with `label` `cylinder-r5-h20` and `transient` `false`  
**And** the new entry carries a usable handle — verify: `query_tree_summary` on that handle returns `OK` and names the object  
**And** the geometry agrees with the reference — verify: `query_mass_properties` returns `volume` `1570.7963` within `rel: 0.001`, and a `bbox` of 10 x 10 x 20 mm  
**And** the adopted handle behaves like an MCP-opened one — verify: `mcp query_screenshot {doc:<newHandle>, view:{include:["<Object>"]}}` returns a PNG with `rendered_objects` naming the object; read the PNG and confirm a cylinder, not a box  
**And** no existing handle broke — verify: every handle from the before read still returns `OK` from `mcp query_tree_summary`  
**And** the Start page route was used, not a modal dialog — verify: the run evidence records the entry position, the click route, and a `list_windows` result with only the main window  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<newHandle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test  
**And** *(visual)* the GUI-opened document is the ground truth and the MCP adoption is judged against it — verify: fit FIRST, then capture, so the window and the render share a camera: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-16-after.png"}' | "$FCB_CUA" get_window_state`. `Read` the PNG and name, from the image alone, which document the tab bar and Model panel show. Confirm it is `cylinder-r5-h20`; only then check that `document_list` adopted that same document, and compare the window against the `query_screenshot` render of the same handle. Where they disagree the window wins, and the disagreement is recorded as a finding against the bridge in `$RUN_DIR/bugs.md`. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<newHandle>}
```
Do not save.

---

### TC-13-17: A GUI-side recompute agrees with the bridge

**Priority**: High
**Design Ref**: `verification-design.md` §6.3 (recompute grading), `integration-mcp-freecad.md` §3 (GUI mode, addon lifecycle)

A typed mutation and a GUI property edit both recompute at once, so neither leaves a pending
recompute. The **Touched route** does: `script_exec` with `recompute:false` sets a property and the bracket does not
recompute it. `verify_recompute` recomputes before it reads (`verify.py:435-437`), so
it can never see a Touched object and is not used as the dirty probe here. The MCP-side dirty
probe is `query_screenshot`, which reads object state without a recompute
(`screenshot.py:164-170`). The document is closed without saving.

**Given** `TC13Pad` is open with its 5 mm `Pad`, built with the TC-13-10 Given and pad call — verify: `mcp query_mass_properties {doc:<handle>, object:"Pad"}` returns `volume` `3000.0`  
**And** the document has a pending recompute, set through the Touched route — verify: the call below returns `OK` with `value_repr` `['Touched']`  
```bash
mcp script_exec {doc:<handle>, recompute:false, code:"doc.getObject('Pad').Length = 12\nresult = doc.getObject('Pad').State"}
```

**When** the dirty state is recorded from MCP and the tree markers from the GUI  
```bash
mcp query_screenshot {doc:<handle>, view:{include:["Pad"]}}
```
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-17-touched.png"}' | "$FCB_CUA" get_window_state
```
**And** the recompute is triggered from the GUI: Edit > Recompute (`Std_Refresh`, menu text `Recompute`, `CommandDoc.cpp:1608`). It is enabled only while the active document must recompute (`CommandDoc.cpp:1659-1662`). If the menu leaf is refused, click the `Recompute` toolbar button by `element_token` from a fresh snapshot.  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"include_screenshot":false}' | "$FCB_CUA" get_window_state
# press menu leaf Edit > Recompute (test-plan §6, "Menu route")
```
If neither GUI route lands, fall back to `mcp document_recompute {doc:<handle>}` and record that the
GUI route was unavailable. That is a route limitation, recorded, not a product defect.
**And** both sides are re-read  
```bash
mcp document_recompute {doc:<handle>}
mcp query_screenshot {doc:<handle>, view:{include:["Pad"]}}
mcp query_mass_properties {doc:<handle>, object:"Pad"}
```
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-17-clean.png"}' | "$FCB_CUA" get_window_state
```

**Then** both sides agree the document was dirty — verify: the first `query_screenshot` has `render.dirty_document: true` and its text contains `Document dirty (pending/broken recompute)`, AND `$RUN_DIR/evidence/tc-13-17-touched.png` shows the 3D view still drawing the 5 mm pad, and the snapshot taken before the recompute lists `Button "Recompute"` with `enabled: true`. The `Pad` row carries the touched marker only when the `Body` row is expanded; a UIA click on a tree row does not expand or select it on FreeCAD 1.1.4, so the marker is read only when the row is already expanded  
**And** both sides agree it is clean after — verify: `document_recompute` returns `OK` with `touched: 0` and `errors: []` after the GUI recompute (with the fallback, the first `document_recompute` reports `touched` greater than 0, and a second call reports `0`), the second `query_screenshot` has `render.dirty_document: false`, AND `$RUN_DIR/evidence/tc-13-17-clean.png` shows the taller 12 mm pad  
**And** no object is marked on one side only — verify: any object the GUI tree marks with an error is named in `document_recompute` `errors`, and the reverse  
**And** the geometry settled — verify: `mcp query_mass_properties {doc:<handle>, object:"Pad"}` returns `volume` `7200.0`, the value implied by the changed parameter, not `3000.0`  
**And** the route actually used is recorded — verify: the run evidence states whether the Edit > Recompute menu, the `Recompute` toolbar button, or the `document_recompute` fallback produced the recompute  
**And** *(visual)* the model is framed — verify: `mcp view_fit_viewport { doc: "<handle>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test  
**And** *(visual)* the tree markers are the ground truth and the MCP verdict is judged against them — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-17-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-17-touched.png` and `$RUN_DIR/evidence/tc-13-17-after.png` and say what each shows: the 5 mm pad before, the taller 12 mm pad after, and, where the `Body` row is expanded, the touched marker on the `Pad` row before and not after; only then check that the `dirty_document` flags agree with what you saw. A cleared MCP dirty flag over an unchanged 5 mm pad is a parity defect. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handle>}
```
Do not save.

---

### TC-13-18: A GUI-side close removes the document from MCP and invalidates the handle

**Priority**: High
**Design Ref**: `mcp-tools-design.md` §1.1 (handle resolution), `data-contracts-design.md` §9 (closed status set)

**Given** two documents are open — verify: `mcp document_list {}` returns two entries; both handles return `OK` from `mcp query_tree_summary`  
**And** neither document has unsaved changes, so no save prompt appears — verify: the window title from `list_windows` and the document tabs show no `*` modified marker  

**When** both handles and the GUI state are recorded  
```bash
mcp document_list {}
```
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-18-before.png"}' | "$FCB_CUA" get_window_state
```
**And** document A is closed from the GUI. To make document A the active document, activate it through the `Next` or `Previous` leaf of the `Windows` menu (the numbered entries expose only `Activates this window`, so an entry cannot be chosen by name), pressed until the `list_windows` title names document A. A UIA or pixel click on the root tree row does not change the active document on FreeCAD 1.1.4. Then press the `Close` leaf of the `File` menu, which closes the active document; no keystroke is needed.  
```bash
# press the Next leaf of the Windows menu until the list_windows title names document A (test-plan §6, "Menu route")
echo '{"pid":<PID>}' | "$FCB_CUA" list_windows
# press menu leaf File > Close (test-plan §6, "Menu route")
```
The Given guarantees no save prompt: `File > Close` on a modified document opens a modal prompt,
and the press then blocks until it closes. Never accept a save on a golden model.
**And** the GUI state is confirmed and the MCP side read  
```bash
echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-18-after-close.png"}' | "$FCB_CUA" get_window_state
```
```bash
mcp query_tree_summary {doc:<handleA>}
mcp query_mass_properties {doc:<handleA>, object:"<Object>"}
mcp document_close {doc:<handleA>}
mcp document_list {}
```
Issue the stale calls before `document_list`: they must refuse on their own, not because a list
call pruned the handle first.

**Then** the GUI closed it — verify: `Read` `$RUN_DIR/evidence/tc-13-18-after-close.png` and confirm the tab bar and Model panel show no document A. `verify_state` with `exists:false` is refused by the driver (snapshots are not exhaustive), so the PNG is the judgement  
**And** `document_list` dropped it — verify: the post-close `document_list` returns one entry, and its handle is `<handleB>`  
**And** every stale read refuses with INVALID_INPUT — verify: `query_tree_summary` and `query_mass_properties` on `<handleA>` both return `INVALID_INPUT`, not `WORKER_CRASHED` and not `OK` with empty data  
**And** the stale close is also a clean refusal — verify: `document_close {doc:<handleA>}` returns `INVALID_INPUT`, not a crash  
**And** FreeCAD and the bridge survived — verify: `docker exec -u cua fcb-desktop pgrep -f '^/opt/freecad/usr/bin/freecad'` reports the same pid, and `mcp query_capabilities {}` returns `OK`  
**And** document B is unharmed on both sides — verify: `mcp query_tree_summary {doc:<handleB>}` returns `OK`, and its tree root is still visible in `$RUN_DIR/evidence/tc-13-18-after-close.png`  
**And** *(visual)* the model is framed — verify: run Show All, then `mcp view_fit_viewport { doc: "<handleB>" }` returns `OK`; if it does not, or if the scenario is grading GUI-side ground truth, fit through the GUI instead with the **Fit All** toolbar button resolved by `element_token` from a fresh `get_window_state` snapshot (`invoke_menu(["View","Fit All"])` is refused on FreeCAD 26.3 with `menu_path_unavailable`; the toolbar click returns `route: "accessibility"` and reframes the view), which touches none of the code under test. Rule 4 records `invoke_menu(["View","Fit All"])` as REFUSED on FreeCAD 26.3 with `menu_path_unavailable` at segment 1; when it is refused, fall back to the `Fit All` toolbar button by `element_token`, which is also GUI-side and touches none of the code under test  
**And** *(visual)* the GUI close is the ground truth and the MCP document set is judged against it — verify: `echo '{"pid":<PID>,"window_id":<WID>,"screenshot_out_file":"$RUN_DIR/evidence/tc-13-18-after.png"}' | "$FCB_CUA" get_window_state`, then `Read` `$RUN_DIR/evidence/tc-13-18-before.png` and `$RUN_DIR/evidence/tc-13-18-after.png` and list the tabs and tree roots you can see in each. Document A's tab and tree root are present before and absent after, and document B is still shown; only then check that the `document_list` entry for document A disappeared to match. A window without document A while MCP still lists it is a finding against the bridge, recorded in `$RUN_DIR/bugs.md`. The judgement is on the pixels alone — no MCP status or render may stand in for looking at the image.  

**Cleanup**:
```bash
mcp document_close {doc:<handleB>}
```
Do not save either document.

---

## Divergence handling

- A number that matches while the pixels disagree is a **defect**, not a tolerance. Every geometry
  and render scenario here carries a visual assertion for that reason. Record the exact difference
  and stop; do not pass on numbers alone.
- Where the window and the MCP report disagree, **the window wins**. Per Rule 0 the bridge is the
  code under test, so an MCP envelope field, status, or `query_screenshot` render is a claim, never
  the test result. Record the disagreement in `$RUN_DIR/bugs.md` as a finding against the bridge.
- A `verify_state` result of `unknown` is inconclusive, never a pass. Re-snapshot and read the
  screenshot directly. If it stays unresolvable, record the scenario as inconclusive with the
  observed tree and PNG.
- An `effect: "unverifiable"` result is neither a pass nor a fail. The verdict comes from the MCP
  state read or the fresh screenshot that follows it.
- A GUI action that cannot be reached — a refused menu press, a Qt popup that cannot be
  enumerated — is a **route limitation**. Record the exact refusal, name the fallback used, and
  grade the parity assertion through the fallback. Do not report the product as broken for a
  driving limitation, and do not report a pass without saying which route produced it.
- A label that changes without the operator intending it means a keystroke reached the inline
  rename editor. Undo with `Ctrl+Z` at `delivery_mode:"foreground"`, confirm the label through
  `query_tree_summary`, and re-run the step from a fresh snapshot. TC-13-15 grades this on
  purpose; anywhere else it invalidates the step.
- A mutated golden model that reaches `document_save` invalidates every later run in the suite.
  Every scenario that mutates a fixture closes without saving, and the Cleanup block says so.
