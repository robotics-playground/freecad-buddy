# Phase P1 — UAT Runner (TC-01 session lifecycle and transport)
Start 2026-12-09T23:56:18+07:00, end 2026-12-10T00:08:00+07:00. FreeCAD pids used: 32977 (pre-existing, stopped), 33155, 36146, 36389, 36605 (SIGKILL), 36804, 37041, 37241 (final). `<live version>` = 26.3.0.

| Scenario | Priority | Verdict | Evidence | Note |
|---|---|---|---|---|
| TC-01-01 | Critical | PASS | evidence/tc-01-01-after.png | Listener 127.0.0.1:41835, spawned proxy pid 33203 owns :8765, venv cmdline right, single serve process, no spawn failure. Visual: whole iso box, panel "Start Part" does not occlude. |
| TC-01-02 | Critical | PASS | tc-01-02-before/after.png, tc-01-02-e2e_report.json, tc-01-02-server.stderr.log | exit 0, 29/29, all_passed True, volume=6000.0, all verify_export OK, no fault strings, GUI bridge OK. Both PNGs: same whole box, no extra window/dialog. Sweep writes to ignored `_automation/` (copied to evidence). |
| TC-01-03 | Critical | FAIL (test-case defect) | tc-01-03_tools_list.json, tc-01-03-after.png | Count is 56, Then says 46. Family counts live: document_ 8, query_ 11, verify_ 6, export_ 3, sketch_ 8, feature_ 17, preview_ 1, view_ 1, script_ 1 vs written 7/8/6/3/8/11/1/1/1. Other Thens PASS: no export_self_read_*, script_exec present, 13 read-only names present, additionalProperties False for all 56. Visual PASS. Stale expected numbers (test-plan.md:9 also says 46). Recorded live count: 56. |
| TC-01-04 | Critical | PASS | tc-01-04-after.png | All 9 banner keys, render gui_constructed, exec_enabled true in MCP and raw rpc_hello (proxy stopped, hello caps = gui/qt_loop/exec_enabled; version in result.freecad_version), title "FreeCAD 26.3.0". Proxy restarted by hand with AUTO_APPROVE=1, SCRIPT_EXEC=1 (pid 35767, later 36017). Doc kept open from TC-01-03 (its Given state already met). |
| TC-01-05 | High | FAIL (test-case defect) | tc-01-05-budgets.txt, tc-01-05-after.png | Given sha equal. 4 budgets, preview_dry_run sole 180, all sketch_/feature_/export_ 120, mutating flags right, document_open/close mutating True: PASS. FAIL: 30 s set is 12 names (extra `query_parameters`) not 11; 60 s set is 6 names (extra `query_interference`, `query_section`) not 4. Stale list. Visual PASS. |
| TC-01-06 | Critical | PASS | tc-01-06-before/after.png | -32004, "contract version unsupported", data {"supported":["1"]}, no capabilities, 2nd readline '', listener OK. Same whole box in both PNGs. |
| TC-01-07 | Critical | PASS | tc-01-07-before/after.png | Both attempts -32000 "auth failed", no disclosure, "token mismatch; closing" count 2, listener OK. Visual unchanged. |
| TC-01-08 | Critical | PASS | tc-01-08-before/after.png | -32002 "handshake required", id 3, frame2 '', non-JSON gives id null, log line present, listener OK. Visual unchanged. |
| TC-01-09 | High | PASS | tc-01-09-discovery.json, tc-01-09-after.png | 8 keys exact, mode -rw-------, pid=33155 comm freecad, 127.0.0.1:41835 LISTEN by it, contract "1", version 26.3.0, token authenticated with proxy stopped, `$FCB_USER_DIR/../Mod` absent (exit 2). Proxy restarted by hand. |
| TC-01-10 | High | PASS | tc-01-10-before.png; after: get_window_state on dead pid fails "stale or no longer running", list_windows has no FreeCAD window | Exit leaf pressed; File>Exit raised an "Unsaved Document" dialog (Show All makes the doc dirty "*"); pressed Discard. Then: process gone, rpc-33155.json gone, :8765 free. Proxy pid from spawn line (33203) was already killed by me in TC-01-04, so "child terminated with parent" was checked on the hand-started proxy 36017: gone. Only one discovery file existed, so "other pids unchanged" is trivial. |
| TC-01-11 | High | BLOCKED (Given unmet: no discovery file names a dead pid) | none | Dir held only the live rpc-<pid>.json after TC-01-10. `RpcListener._sweep_orphan_discovery` (src/freecad_buddy/adapters/rpc_listener.py:266) deletes dead-pid records at every start, so after a relaunch the Given "normally already holds several" cannot hold; a kill -KILL leaves one only until the next start. Not run; no stale record fabricated. |
| TC-01-12 | High | PASS | tc-01-12-before/after.png | Proxy 36192 killed, hand-started (36280); FreeCAD 36146 alive, rpc json byte-identical, same handle gives OK tree, document_list shows box-10-20-30, fit through restarted proxy OK. Same whole box. |
| TC-01-13 | Medium | PASS | tc-01-13-after.png | NO_AUTO_MCP=no: listener started, log line verbatim, :8765 free, rpc file exists. CLI: exit 2 with exact stderr for both (run with the managed venv python `FreeCADBuddy/venv/bin/python`: `fcb-py -m freecad_buddy.hosts.main` fails "No module named freecad_buddy" without `import FreeCAD` first; see finding). Visual: menu bar, "Unnamed" in tree, empty 3D view, nav cube, no dialog. |
| TC-01-14 | High | PASS | tc-01-14-before/after.png | kill_app refused (standard mode), used kill -KILL 36605. Connect refused 0.01 s; FreeCAD and proxy 36651 gone, :8765 not LISTEN, proxy log count 1, stale rpc-36605.json present before relaunch. Relaunch 36804: new proxy 36850 != 36651, healthz freecad_pid 36804, no "MCP proxy not started", new token differs, old token gets -32000. Killed pid does not capture. Before PNG shows top view (rectangle) of box, whole; after PNG iso box, whole. Stale file is swept by the new FreeCAD start (see TC-01-11), so cleanup rm found nothing. |
| TC-01-15 | Critical | PASS | tc-01-15-before/probed/after.png | healthz 200 JSON, service freecad-buddy-mcp-proxy, freecad_pid 36804, session_id present, token absent. Foreign http.server held :8765 (pid 36999): ERROR count 1 with the exact message, no spawn line, :8765 LISTEN only on 36999, rpc-37041.json present. Visual: Unnamed doc, empty view, nav cube, no dialog. Holder killed. |

FINDINGS:
- test-case defect, TC-01-03: tool count 56 and family counts differ from written 46 and 7/8/11 (document_ 8, query_ 11, feature_ 17). test-plan.md:9 also says 46.
- test-case defect, TC-01-05: 30 s set has 12 names (extra query_parameters); 60 s set has 6 (extra query_interference, query_section).
- test-case defect, TC-01-11: Given needs a stale discovery file; the listener sweeps dead-pid files at each start (rpc_listener.py:266), so the state is not reachable after a relaunch. Scenario BLOCKED.
- test-case defect, TC-01-10: Given "no unsaved document" is true for `transient`, but Show All dirties the doc, so File>Exit raises "Unsaved Document"; Discard was pressed.
- harness limit, TC-01-13: `$FCB_PYTHON -m freecad_buddy.hosts.main` is not importable through `fcb-py` (needs `import FreeCAD` first); the managed venv python was used. Also TC-01-02's H1 stdio sweep lists 56 tools while the GUI list also has 56 (no divergence seen).
- harness limit, all: "Start Part / New Body" panel at top right is visible in every capture; it never covered the part.
- agent execution fault (minor), TC-01-04: first raw rpc_hello read used the wrong key for version; hello was repeated, result recorded above. Proxy was stopped twice, restarted by hand.

LAUNCHES:
- 23:56:36 start (no env) pid 33155
- 00:01:47 start (no env) pid 36146 (TC-01-10 cleanup)
- 00:02:43 start FREECAD_BUDDY_NO_AUTO_MCP=no pid 36389 (TC-01-13)
- 00:03:31 start (no env) pid 36605 (TC-01-13 cleanup; SIGKILLed in TC-01-14)
- 00:04:23 start (no env) pid 36804 (TC-01-14)
- 00:05:34 start (no env, :8765 held by http.server) pid 37041 (TC-01-15)
- 00:06:30 start (no env) pid 37241 (final; healthz freecad_pid 37241; document_list 0 documents; watchdog all ok)
