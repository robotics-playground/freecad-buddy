# Epic 14 close-loop harness proof — 2026-12-09

Verifier: `closeloop-epic-14`. Commit `e8aac7ea` (branch `docs/gui-responsiveness-architecture`).
No product code changed. Nothing committed. No host FreeCAD, no host `cua-driver`, no `cua-vm`.

## Output contract

| Field | Value |
| --- | --- |
| Level enabled | UAT (GUI, container `fcb-desktop`) |
| Tool | `cua-driver` 0.28.1 (`/usr/local/bin/cua-driver`, MCP `cua-driver-docker`); FreeCAD 1.1.4 (`/opt/freecad/usr/bin/freecad`); bridge MCP `freecad-buddy-docker` (`http://127.0.0.1:18765/mcp`) |
| Command | `uv run python tests/close-loop/check_harness.py`; journey by MCP calls (section 3) |
| Verdict | `PASS` |
| Evidence | `tests/uat/run/2026-12-09-epic14-closeloop/evidence/01-green-cube-in-tree.png`, `02-red-after-close.png`, `03-green-restored.png`. Window 1600x949 at (0,51), screenshot 1568x930, X11 `:1`, Mesa software render |
| Falsified | (a) Assert tree item `CloseLoopCylinderMissing`: `verify_state` status `unknown`, `matches: 0`. (b) After `document_close`, assert tree item `CloseLoopCube`: status `unknown`, `matches: 0`; `query: "CloseLoop"` returns 0 of 349 elements; title `FreeCAD 1.1.4`; screenshot shows empty Model tree and Start page. Restore gave `satisfied` again |
| Not proven | FreeCAD 26.3 (Story 14.3); `verify_state` cannot assert absence (`exists:false` is rejected), so red shows as `unknown`, not `unsatisfied`; `journey_box.py` not run in this task; menu and widget presses not exercised (read-only tree checks only) |

## 1. Scan

| Check | Found |
| --- | --- |
| Target | Desktop. FreeCAD 1.1.4 GUI + FreeCAD Buddy release addon in Linux container `fcb-desktop` (amd64 under Rosetta on arm64 Mac) |
| Start | `docker exec -u cua fcb-desktop fcb-freecad start`, then wait for a number in `freecad_pid` of `curl -fsS http://127.0.0.1:18765/healthz` |
| Stop | `docker exec -u cua fcb-desktop fcb-freecad stop` |
| Status | `docker exec -u cua fcb-desktop fcb-freecad status` (prints pids and healthz) |
| GUI tool | `cua-driver` 0.28.1 via MCP `cua-driver-docker` (cache proxy over `docker exec -i -u cua fcb-desktop fcb-cua-mcp`). `--version` also prints an update notice for 0.73.7; ignored per `CONTAINER.md` (version pinned in Dockerfile) |
| Bridge | MCP `freecad-buddy-docker`, upstream `http://127.0.0.1:18765/mcp` |
| Evidence path | `/repo/tests/uat/run/<run>/` in container = `tests/uat/run/<run>/` on host (only writable mount) |
| What existing harness proves | `check_harness.py`: accessibility chain only — late-session D-Bus address for MCP, AT-SPI registry, GTK element counts via serve and MCP, FreeCAD `QT_LOGGING_RULES` deadlock guard, FreeCAD tree holds File/Edit/View. `journey_box.py`: MCP-built box visible in 3D view by solid-pixel share (README) |

`check_harness.py` reads: every action goes through `docker exec -i -u cua fcb-desktop ...` (`in_container`, `serve_call`, `mcp_state`). It never starts FreeCAD; it reads the running one (`pgrep ... /opt/freecad/usr/bin/freecad`). No host FreeCAD path. Not edited.

## 2. `check_harness.py` result

```text
PASS mcp-session-env: cua-driver mcp address='unix:path=/tmp/dbus-Qa8RSZgpbr,...' session address='unix:path=/tmp/dbus-Qa8RSZgpbr,...'
PASS registry-childcount: Registry ChildCount=11
PASS gtk-elements-serve: Xfce4-panel element_count=4 error=None
PASS gtk-elements-mcp: Xfce4-panel element_count=4 error=None
PASS freecad-logging-rule: FreeCAD QT_LOGGING_RULES='qt.accessibility.atspi.warning=false'
PASS freecad-elements: FreeCAD element_count=349 missing menu items=[] error=None
exit=0
```

Counts: 6 PASS, 0 FAIL. Ran against FreeCAD pid 1166 (the instance up before this task).

## 3. Journey

1. `fcb-freecad stop` → `fcb-freecad: stopped`; `status` → `freecad pids:` (empty), healthz unreachable.
2. `fcb-freecad start` → healthz `{"freecad_pid":2319,...}` after about 6 s.
3. `document_list` → `0 open document(s)`.
4. `document_create {label:"Epic14CloseLoop"}` → `OK`.
5. `feature_part_primitive {kind:"box", name:"CloseLoopCube", 30x20x10 mm}` → `OK`, volume 6000, `post_verify.passed: true`.
6. `view_fit_viewport` → `fitted: true`, ratio 0.95.
7. `list_windows` → FreeCAD pid 2319, window 33554530, title ` Epic14CloseLoop - FreeCAD 1.1.4`.
8. `get_window_state {query:"CloseLoop"}` → 661 elements total; `tree item "Epic14CloseLoop"` (index 493, frame x12 y203) and `tree item "CloseLoopCube"` (index 496, x24 y221).
9. `verify_state` both tree items → `satisfied`, 2 stable samples.

What I see in `01-green-cube-in-tree.png`: FreeCAD Part Design workbench. Model panel shows `Epic14CloseLoop` with child `CloseLoopCube` (eye icon, visible). 3D view shows one grey shaded box in isometric view, fitted, black edges, no clipping. Tab `Epic14CloseLoop : 1*`. Tasks panel shows `Start Part / New Body`. No error dialog. Status bar `53.31 mm x 30.05 mm`.

## 4. Falsification

| Step | Assert | Result |
| --- | --- | --- |
| Wrong name | tree item `CloseLoopCylinderMissing` exists | `status: unknown`, `matches: 0`, `unknown_reason: observation_unavailable` → red |
| `document_close` (bridge) | tree item `CloseLoopCube` exists | `status: unknown`, `matches: 0` → red. `get_window_state query:"CloseLoop"` → `returned_element_count: 0` of 349; title `FreeCAD 1.1.4` |
| Restore: recreate doc + same box + fit | both tree items exist | `satisfied`, stable; `03-green-restored.png` matches `01` |

What I see in `02-red-after-close.png`: Model panel empty. Only `Start` tab. 3D area shows FreeCAD Start page with first-run "Welcome to FreeCAD" panel (language, units, theme, `Done`). No box anywhere.

Note: `unknown` is the driver's red here. `verify_state` rejects `exists:false` and never returns `unsatisfied` for a missing element, because the AT-SPI walk is not proven exhaustive (`elements_complete: false`). A gate that reads only `status == "satisfied"` as green is correct; a gate that waits for `unsatisfied` never fires.

## 5. End state

- `document_list` → `0 open document(s)`.
- healthz → `{"service":"freecad-buddy-mcp-proxy","freecad_pid":2319,"session_id":"9fe273d548cf4fe7"}`.
- cua session `epic14-cl` ended.
- Two `cua-driver mcp` processes stay in the container (pids 1643, 1944). Their parents are the host cache proxies `mcp_cache_proxy.py --server cua-driver-docker` started 15:19:33 and 15:23:25 — Claude Code MCP connections, not left by this task.
- FreeCAD pid changed from 1166 to 2319 (task step 3 asked for the restart).

## Appendix — capability note

- Target: desktop. FreeCAD 1.1.4 GUI + FreeCAD Buddy addon in `fcb-desktop`.
- Tool: `cua-driver` 0.28.1 (MCP `cua-driver-docker`), bridge MCP `freecad-buddy-docker`.
- Command: `uv run python tests/close-loop/check_harness.py`, then the MCP journey in section 3.
- Journey: agent builds `CloseLoopCube` (30x20x10 box) through MCP; FreeCAD Model tree and 3D view show it.
- Evidence: `tests/uat/run/2026-12-09-epic14-closeloop/evidence/`.
- Proven: element tree reads the document and object by name; screenshot shows them; the check goes red (`unknown`, 0 matches) for a missing name and after a close; restore goes green.
- Not proven: FreeCAD 26.3; any screen other than 1600x1000; element presses (menus, buttons) in this run; parity with Windows host rendering.

### `tests/close-loop/README.md` — corrections (not edited)

1. "346 elements on a fresh start" — measured 349 (pid 1166 by `check_harness.py`, and pid 2319 with no document open, after the close in section 4). Suggest "about 350" or drop the number.
2. README does not say how a negative assertion reads. Suggest one line: `verify_state` returns `unknown` (never `unsatisfied`) for a missing element and rejects `exists:false`; treat anything other than `satisfied` as red, and prove absence with `get_window_state query:` returning 0 rows plus the screenshot.
3. Fresh start shows FreeCAD's first-run "Welcome to FreeCAD" panel on the Start page. Not a defect, but a screenshot reader should expect it.

No other errors found. README start, stop, endpoints and helper commands match what ran.
