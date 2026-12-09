# TC-S143: FreeCAD 26.3 container smoke (Story 14.3, Q3 and Q4)

Proves that the `fcb-desktop` image runs FreeCAD 26.3, that the bridge builds geometry in the
live GUI, and that `cua-driver` reads the FreeCAD 26.3 widget tree and captures the window.
The MCP envelope is a claim of the code under test. The tree read and the screenshot come from
`cua-driver`, outside the product. The lead reads every screenshot.

**Host**: GUI through the H2 proxy in `fcb-desktop`. Tools: MCP `freecad-buddy-docker` (`mcp ...`)
and MCP `cua-driver-docker` (`cua ...`). Never use `cua-vm`, host `freecad-buddy` or host
`cua-computer-use`. No FreeCAD on the host.

**Run folder**: `$RUN_DIR` = `/repo/tests/uat/run/2026-12-09-s14-3-uat-r1` (container path; host
path `$PROJECT_ROOT/tests/uat/run/2026-12-09-s14-3-uat-r1`). Write every screenshot and note there.

## Preconditions

- [ ] FreeCAD runs in the container (verify: `docker exec -u cua fcb-desktop fcb-freecad status` shows a number after `freecad pids:`, and `curl -s http://127.0.0.1:18765/healthz` shows the same number in `freecad_pid`)
- [ ] No document is open (verify: `mcp document_list` returns `0 open document(s).`)
- [ ] The FreeCAD window is known (verify: `cua list_windows {on_screen_only: true}` has one record with `app_name` `FreeCAD` and a `title` that starts with `FreeCAD 26.3`; record its `pid` as `<pid>` and its `window_id` as `<wid>`)

---

### TC-S143-01: A box made through the bridge shows in the FreeCAD 26.3 tree and view

**Priority**: P0
**Design Ref**: AD-11; quality bar `quality-bar-14-3.md` Q3, Q4; `tests/close-loop/README.md`

**Given** the preconditions hold  
**And** the bridge reports FreeCAD 26.3 — verify: `mcp query_capabilities {}` returns `status` `OK` and `structured_content.freecad_version` starts with `26.3`  
**When** `mcp document_create {label: "s143_bracket_blank"}` runs — verify: `status` `OK`; record the handle as `<doc>`  
**And** `mcp feature_part_primitive {doc: <doc>, kind: "box", name: "BracketBlank", length: {value: 40, unit: "mm"}, width: {value: 20, unit: "mm"}, height: {value: 10, unit: "mm"}}` runs — verify: `status` `OK`  
**And** `mcp view_fit_viewport {doc: <doc>}` runs — verify: `status` `OK`  
**Then** `mcp query_mass_properties {doc: <doc>, object: "BracketBlank"}` returns `status` `OK`, volume `8000` (within 0.01) and `is_valid` true  
**And** `cua get_window_state {pid: <pid>, window_id: <wid>, query: "BracketBlank", screenshot_out_file: "$RUN_DIR/01-box-on-26.3.png"}` returns `returned_element_count` of 1 or more, one element label equal to `BracketBlank`, and `screenshot_file_path` equal to that file  
**And** `cua verify_state {pid: <pid>, window_id: <wid>, expect: [{element: {selector: {label_contains: "BracketBlank"}, exists: true}}]}` returns `status` `satisfied` (any other status is a FAIL)  
**And** the file `$PROJECT_ROOT/tests/uat/run/2026-12-09-s14-3-uat-r1/01-box-on-26.3.png` exists on the host and is larger than 10 kB (verify: `ls -l`)  

**Cleanup**: `mcp document_close {doc: <doc>}`, then `mcp document_list` returns `0 open document(s).`

---

### TC-S143-02: Closing the document empties the tree in the FreeCAD 26.3 GUI

**Priority**: P1
**Design Ref**: AD-11; quality bar Q4; `_bmad-output/implementation-artifacts/epic-14-status.md` Environment (red-after-close proof)

**Given** the preconditions hold  
**And** `mcp document_create {label: "s143_close_probe"}` returns `status` `OK` — record the handle as `<doc>`  
**And** `mcp feature_part_primitive {doc: <doc>, kind: "box", name: "CloseProbe", length: {value: 30, unit: "mm"}, width: {value: 30, unit: "mm"}, height: {value: 5, unit: "mm"}}` returns `status` `OK`  
**And** `cua verify_state {pid: <pid>, window_id: <wid>, expect: [{element: {selector: {label_contains: "CloseProbe"}, exists: true}}]}` returns `status` `satisfied`  
**When** `mcp document_close {doc: <doc>}` runs — verify: `status` `OK`  
**Then** `mcp document_list {}` returns `0 open document(s).`  
**And** `cua get_window_state {pid: <pid>, window_id: <wid>, query: "CloseProbe", screenshot_out_file: "$RUN_DIR/02-after-close.png"}` returns `returned_element_count` `0` and a `total_element_count` above 100 (the tree was read, and the box is gone)  
**And** `cua verify_state {pid: <pid>, window_id: <wid>, expect: [{element: {selector: {label_contains: "Start", role: "frame"}, exists: true}}]}` returns `status` `satisfied` (the Start page is back; any other status is a FAIL)  
**And** the file `$PROJECT_ROOT/tests/uat/run/2026-12-09-s14-3-uat-r1/02-after-close.png` exists on the host and is larger than 10 kB  

**Cleanup**: none needed (the document is closed). If a step fails before the close, leave the document open for the lead.
