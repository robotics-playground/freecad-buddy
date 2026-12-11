# Lead notes (verifier-14-3b)

## R0 / R0b
- R0 seed 2276065224 (drawn), exit 1: 5 PASS, 3 FAIL, 64 ESCALATE. FAILs TC-03-20, TC-04-18, TC-05-08: test-case defects (see case fixes).
- R0b seed 331533412 (drawn), exit 0: the 3 fixed scenarios, scripted checks all met, ESCALATE for agent_check only.
- Lead read: R0 TC-03-20, TC-04-18, TC-05-08 (fail), TC-04-01 (first of TC-04), TC-04-02 (sample), TC-04-12 (no pixel check), TC-14-02 (first of TC-14), R0b TC-05-08. All show whole, unclipped, right-shaped parts. Floating "Start Part / New Body" task panel at the 3D view top right in every capture; in TC-04-12 it hides part of the top-right mirrored body.
- R0b TC-05-08 Pad sample rgb [0,0,0]: sample point lies on the box's front vertical edge line; not a defect.

## Case fixes (test-case defects)
| Case | Fix | Evidence |
|------|-----|----------|
| APPENDIX-B:84 | `H1 ok 1.1.4` -> `H1 ok 26.3.0` | `fcb-py` prints `H1 ok 26.3.0` |
| tc-04-18.json (2 regexes) | `Origin001` row carries label `"Origin-Point"` on 26.3 | `App/Datums.cpp:271` `tr("Origin-Point")`; R0 observed tree |
| tc-05-08.json, TC-05-08 Given | `value_repr` `0` -> `1` | 26.3 `DocumentPyImp.cpp` `getUndoMode` returns 1, `setUndoMode` is empty |
| tc-03-20.json, TC-03-20 | moved support -> CLEAN, commits, volume 72000, sketch z 30 (new step `boss_z`) | decision note 017 (2026-11-25), after the case's last edit (2026-11-18); R0 observed CLEAN counts.PASS 3, BossProfile com z 30 |
| TC-01-03, test-plan §1 | tool count 46/45 -> 56/55; families document_ 8, query_ 11, feature_ 17 | `tool_specs()` lists 55 |
| TC-01-05 | 30 s set +`query_parameters` (12); 60 s set +`query_interference`, `query_section` (6) | `tool_specs()` timeouts |
| TC-01-11 Given/Cleanup | plant `rpc-999999.json` (start sweep deletes dead records) | `adapters/rpc_listener.py:266` |

| TC-02-08 Given + visual | datum attachment as `mapped_name`; visual Then first toggles the axis cross and hides the infinite datum plane | P2 note: `attachment kind must be 'mapped_name'`; origin hidden, plane fills the view |
| TC-05-07 recipe + Cleanup | also patch `transaction.fingerprints_equal`/`massprops_equal` to mismatch (26.3 abort always restores) | P5: recipe gave `rolled_back_verified`, wrapper never called |
| TC-05-16 | doc B moved support -> CLEAN, OK, 72000; REPOINTED coverage pointed to TC-18-03 | decision 017; P5 observed CLEAN counts.PASS 4 |
| TC-18-03 (03d) | vertical-edge axis: 26.3 keeps the mapped name -> OK/CLEAN; added visual of the axis on its edge | builder finding 8; P6 observed OK, CLEAN, axis on edge |
| TC-07-16 | multi-object failure target `[<OBJ>, <OBJ>]` -> `[<OBJ>, "NoSuchObject"]` | `usecases/exports.py:111` repeated names collapse (Story 13-5) |
| TC-08-17, TC-08-19 | gated set 19 -> 26 (8 sketch_, 17 feature_, document_object_delete) | `tool_specs()` input schemas with `confirm` |
| TC-11-03 | after line carries `fingerprint_before` (script_exec bracketed, `tool_catalog.py:1564`) | P11 observed line 2 `4f53cda1...` |
| TC-11-04 | previewable list = gated set incl. `document_object_delete` | `tool_specs()` |
| TC-11-01/02 text | 46/45 -> 56/55 | `tool_specs()` |
| TC-13-03, -09, -14 (+ Preconditions) | 26.3 opens the golden visible (stored `Visibility` true): new hidden fixture `evidence/box-hidden.FCStd` (App-only saveAs in the container) for 03/14; 09 expects the fit OK and a framed box | `Document.xml` of `box-10-20-30` line 105-106 `Visibility` `true`; P13 observed `v` |
| TC-14-13 | narrow to 40 % (60 % stays height-bound in the 1600 x 949 container window) | P14 observed ratio 0.95 before and after at 960 px |
## Rerun queue (fresh runner session at the end)
TC-01-03, TC-01-05, TC-01-11, TC-02-08, TC-05-07, TC-05-09 (stale frame), TC-05-16, TC-18-03 (03d), TC-07-16, TC-08-17, TC-08-19, TC-11-03, TC-11-04, TC-16-04, TC-16-05, TC-16-06 (drawer copy now in evidence/), TC-13-02 (hover via `move_cursor` with `scope:"desktop"`, container desktop only), TC-13-03, TC-13-09, TC-13-14, TC-14-13, TC-10-12 (from a fresh `fcb-freecad start`, addon-spawned proxy), TC-06-12 (first, in a fresh FreeCAD with AntiAliasing unset); after the f7cce5d1 rebuild: TC-03-15 (D-1), TC-04-05 (D-2), look at TC-04-04/06/15

## Accepted / not fixed
- TC-02-13 FAIL (harness limit): container image has no colour-emoji font; U+1F527 draws as tofu in tree and tab. CJK fine. Fix belongs in `tests/close-loop/docker/` (add an emoji font), not in the case.
- TC-02-05, TC-02-07 PASS with caveat: the row click a Then needs leaves a selection highlight in the after image.
- TC-02-15: the MCP client turns `doc: 12345` into a string, so the non-string guard is not reached from this client (known, test-plan §10 "H2 and H1 refuse the same way").

## Product defects
- D-1 (High): TC-03-15 negative unsigned Distance commits a collapsed sketch on 26.3. Accepted by lead; fix 03208e46/f9f0ec30.
- D-2 (Medium): TC-04-05 profile sketch left visible, drawn filled on 26.3, hides the through opening. Accepted; fix f7cce5d1.

## P5 notes
- TC-05-08 agent re-run got `rolled_back_verified` (runner R0b got `rolled_back_via_snapshot`): both are honest proofs; the digest after abort matches or not depending on the fingerprint cache. Runner verdict stands for the scripted Thens.
- TC-05-10/12/18 summary text prints `None` (known deferred N-11).

## P6 notes
- TC-06-12 FAIL (cause unproven): render with AA unset shows a stair edge, live viewport smoothed. Suspect: viewport kept TC-06-01's temporary AA=4. Rerun first in a fresh FreeCAD; if it still differs, 26.3 viewport default AA differs from the render mapping (product, render).
- TC-06-11 BLOCKED: no host reports `render=none` (conditional).
- TC-99-01..05 fail as documented. Case wording drift: TC-99 says 46 tools (live 56); its curl to `/mcp` gets 307 (redirect to `/mcp/`).
- Window captures can lag one frame after a fit or a view button (P5 TC-05-09, P6): take the graded capture after a short wait.

## P7 notes
- TC-07-11: GUI File > Import opens the GTK portal dialog, not a Qt `File name:` field; path typed with ctrl+L. 3MF import gives one object named `Alpha`.
- TC-07-20: `view_fit_viewport` INVALID_INPUT on the open-shell fixture; Fit All button used.
- P7 agent used a host Python MCP client to `http://127.0.0.1:18765/mcp` and the cua-driver CLI; Show All via `script_exec` instead of the menu leaf (route deviation, effect same).

## P8 notes
- TC-08-21 NOT RUN (harness limit) for its open-transaction Then: no route leaves a GUI transaction open from `script_exec`; other Thens met.
- TC-08-14: the truncated-token message depends on the cut length (not decodable vs invalid signature).

## P9 notes
- 23 PASS. TC-09-23 case text said 45/46 tools (fixed to 55/56; the Then compares with the start count, so the PASS stands).
- Low case drift: cited line numbers in TC-09-02, -17, -19, -21 moved; TC-09-02 status regex also prints QUEUED/RUNNING.
- TC-09-21: `unexpected: true` reached only by a direct `MethodRegistry` dispatch of a raising handler (no tool reaches the final `except`).
- Stale tool count 45/46 also fixed in TC-03, TC-04 Preconditions, TC-10-?? (line 527), TC-11 (line 229), TC-99 (line 109) -> 55/56.

## P10 notes
- TC-10-12 FAIL: ran on a proxy hand-started by TC-10-04/06 Cleanup, which writes no `mcp-proxy.log`; rerun from a fresh start.
- Weak evidence: several TC-10 `before.png` are copies of `tc-10-01-before.png`, `tc-10-02-after.png` a copy of `tc-10-01-after.png` (same untouched GUI state, per agent). Each other after.png was captured per scenario.
- TC-10-05 needed a calibrated 89 s preview (comb-fuse recipe).

## P11 notes
- 17 PASS, 2 FAIL (stale text, fixed, queued). `fcb-freecad stop` with a modified document open times out and kills FreeCAD (harness).
- Weak evidence: TC-11 before.png of 01-08, 10-16, 18 are copies of `tc-11-01-before.png` (one shared golden).
- Run order changed (09, 17, 19 last) because 17 turns `script_exec` off.

## P12 notes
- TC-12-09 FAIL product defect D-3 (sent to lead): modal Preferences dialog blocks reads; probe `s14-3b-verify/probe_modal.py` TIMEOUT after 130.11 s (budget 30 s).
- TC-16-04/05/06 BLOCKED in P12: fixture missing. Lead copied `3d-printer-ender2v2/versions/v1/cad/kiwibox-drawer-rebuild.FCStd` (byte copy, original not opened, sha256 equal) to `evidence/drawer-copy.FCStd`; queued.
- TC-12-01 case drift: 26.3 New Sketch flow (Attachment panel; `OK` not `Close`; `Vertical Dimension` leaf). Graded PASS by the agent on the 26.3 flow.
- Observation: `INVALID_INPUT` envelopes carry `detail.data.traceback` with container paths (by design per test-plan §10 'Client errors are quiet').
- D-3 lead decision: not a 14.3b blocker; TC-12-09 FAIL (product), routed to Story 14.4.

## P13 notes
- 14 PASS, 4 FAIL: TC-13-02 harness limit (overlay `move_cursor` gives no real hover); TC-13-03/09/14 test-case defect (golden opens visible on 26.3), fixed, queued.
- test-plan §3 rule 5 and many Preconditions still say goldens open hidden; on 26.3 `box-10-20-30` opens visible. Show All stays harmless; not rewritten here (doc drift, low).

## P14 notes
- 22 PASS, 1 FAIL TC-14-13 (test-case defect, fixed, queued). TC-14-15 probe ran on a scratch copy of `src/` (rule: no repo edit).
- TC-14-11 cites `envelope.py:110-113`, text now at 128-129 (low drift).

## RR1 (image f7cce5d1)
- 8 PASS (TC-01-03, -05, -11, TC-03-15, TC-04-05, TC-05-07, -09, TC-07-16), 3 FAIL. D-1 and D-2 fixed in the GUI: negative Distance and zero Radius INVALID_INPUT before the transaction; no profile sketch drawn after pad/pocket/revolve (TC-04-04/06/15 look captures).
- TC-06-12 FAIL -> lead grade PASS (harness limit removed): the window capture is rescaled 1600 -> 1568 px, which blends edges. Native `xwd -root` grab with the key unset: edge 247 / 0 / 155, no blend (`s14-3b-verify/aa-native.xwd`); FreeCAD default for an unset key is None (`Gui/Multisample.cpp:114`); render stair = viewport stair. Case fixed to use a native grab.
- TC-02-08 FAIL -> lead grade PASS: my case fix lacked a zoom-out; `tc-02-08-rr-diag-zoomout2.png` shows the solid away from the axis cross. Case now says press Zoom Out.
- TC-05-16 FAIL -> lead grade PASS: my rewritten Then asked for the external edge, drawn only in edit mode; `tc-05-16-rr-after.png` shows the plate thicker with the circle on the new top face. Then corrected.
