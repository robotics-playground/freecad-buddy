# Verify report: Story 14.3b (infc port, re-capture and pins on FreeCAD 26.3)

Verifier: verifier-14-3b (claude-opus-5-5, effort medium). Dates 2026-12-09 to 2026-12-10 (+07).

**Verdict: PASS at `f7cce5d1`** for Q1-Q10 and Q12. Q11 (GitHub CI) not run: no push.
Open product findings D-3, D-4, D-5 are routed by the leader to Stories 14.4 and 14.9 (not
14.3b blockers). D-1 and D-2 were found by this UAT and are fixed and verified at `f7cce5d1`.

Heads tested:

| Head | What ran there |
|------|----------------|
| `4495be7b` (code of the first verify request; HEAD `f7d27529` docs only) | host gates, infc full, e2e, edge, 4 mutants, pin and lint break-once, Q7, UAT R0 and phases P1-P14 (image matched `4495be7b`) |
| `36079e14` (round 3) | host gates in an export |
| `f7cce5d1` (final: D-1 fix `03208e46`, `f9f0ec30`; D-2 fix `f7cce5d1`) | image rebuilt; host gates in an export; infc full; e2e; edge; 5 mutants; UAT reruns RR1, RR2 |

Evidence folders: `tests/uat/run/2026-12-09-s14-3b-verify/` (gates, mutants, probes) and
`tests/uat/run/2026-12-09-s14-3b-uat-r1/` (UAT: `RUN-CONTEXT.md`, `RULES.md`, `phase-*.md`,
`report.md`, `lead-notes.md`, `runner/`, `runner-r0b/`, `evidence/`).

## Image check

- `4495be7b`: installed `Mod/FreeCADBuddy/freecad_buddy` (docker cp) vs `git archive 4495be7b src/freecad_buddy`: `diff -rq -x __pycache__` empty. Image built 2026-12-09 22:33 +07.
- `f7cce5d1`: rebuilt with `uv run python scripts/build_addon.py --release` and `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f tests/close-loop/docker/compose.yaml up -d --build` (both exit 0, `rebuild.log`). Image 2026-12-10 04:10 +07; same diff empty (`IMAGE_MATCHES_F7CCE5D1`). `H1 ok 26.3.0`.

## Commands and counts

| Gate | Command | `4495be7b` | `f7cce5d1` |
|------|---------|-----------|-----------|
| ruff | `uv run ruff check .` | `All checks passed!` | same (export) |
| scripts | `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | all OK, exit 0 | all OK (export) |
| external | `uv run pytest tests/external -q -p no:cacheprovider` | 17 failed, 2130 passed, 4 skipped | 15 failed, 2133 passed, 6 skipped (export) |
| infc | plan §3 container command (private `FREECAD_USER_HOME`, `FREECAD_BUDDY_WORKDIR`) | `Ran 1548 tests`, `OK (skipped=1)`, exit 0 | `Ran 1558 tests in 166.728s`, `OK (skipped=1)`, exit 0 |
| e2e | `uv run python scripts/automation/run_mcp_e2e.py` | `29/29 checks passed` | `29/29 checks passed` |
| edge | `uv run python scripts/automation/run_mcp_edge_cases.py` | `14/14 edge checks passed` | `14/14 edge checks passed` |

External failures, all Appendix A host-environment: at `4495be7b` 13 `test_fcb_cua_wrapper` + 2
`test_fcb_py_wrapper` (bash 3.2 has no `mapfile`) + `test_parameters_contract` (local reference
clone at main) + `test_uat_runner_container` (Rosetta). The export runs (`36079e14`, `f7cce5d1`) have
only the 15 wrapper failures: an export has no `docs/references/FreeCAD` clone (lexer test skips) and
round 3 fixed the Rosetta test. No new failure. Logs: `host-gates.log`, `host-checks.log`,
`host-36079e14.log`, `host-f7cce5d1.log`, `infc-full.log`, `infc-full-f7cce5d1.log`, `e2e*.log`, `edge*.log`.

## Falsification

All mutants ran in exported copies (`git archive <sha>` into the scratchpad), copied to the container
`/tmp/mut/<name>`, run by my module runner (`MUT_TREE=<tree> freecadcmd run_modules.py infc.<module>`).
The main tree was never mutated.

| Head | Mutant | Change | Result | Log |
|------|--------|--------|--------|-----|
| 4495be7b | control | none | 524 run, OK | `mut-control.log` |
| 4495be7b | Q4 second light | `_add_lighting` adds a 2nd `SoDirectionalLight` | RED 2: `test_every_camera_renders_a_face_inside_the_tone_band (camera='top')`, `test_iso_tone_is_pinned` | `mut-light.log` |
| 4495be7b | Q3 plant no-op | `abort_proof_mismatch` patches nothing (`rollback_plant.py:70`) | RED 7 (`RollbackProofTest` x3, `RegistryRebindTest`, `NoTransactionLeftOpenTest`) | `mut-plant.log` |
| 4495be7b | 3MF regex | `_3MF_OBJECT_TAG` back to the 1.1 form | RED 3 errors `MultiObjectExportTest` | `mut-3mf.log` |
| 4495be7b | cross-doc booking | `open_transactions_on_other_documents` books nothing | RED 3 errors `OtherDocumentTest` | `mut-book.log` |
| 4495be7b | pins | `ci.yml` headless `26.3`->`1.1.4`; `package.xml` freecadmin `1.1`; canary `weekly-`->`1.1.` | each RED on its test (clean 3 + 9 passed) | `pin-breakonce.log` |
| 4495be7b | lint | unused import + outward import in `contracts/status.py` | ruff `Found 4 errors`; `check_imports` `outward import` | `lint-breakonce.log` |
| f7cce5d1 | control | none | 402 run, OK | `mutf7-control.log` |
| f7cce5d1 | m2 no-op restore | `_restore_from_snapshot` returns the document | RED 9, incl. `test_a_fillet_that_cannot_build_when_the_abort_restores_nothing_is_restored_from_snapshot` (red-team N1, the ported `test_feature_tools.py` test) | `mutf7-m2.log` |
| f7cce5d1 | m11 purge guard | signature compare removed (`verify.py`) | RED 1 `test_should_keep_the_touched_flag_when_a_solve_moves_the_geometry` | `mutf7-m11.log` |
| f7cce5d1 | D-1 guard | `Distance` dropped from `_POSITIVE_DATUM_TYPES` | RED 4 (point-to-point and edge length, -5 and 0) | `mutf7-mD.log` |
| f7cce5d1 | circle gap | `_is_circle_gap` returns `False` | RED 1 error `test_a_circle_to_circle_gap_accepts_a_negative_value_and_is_met` | `mutf7-mC.log` |
| f7cce5d1 | D-2 hide | pad/pocket op `hidden = []` instead of `_hide(document, [profile])` | RED 2 (pad, pocket hide tests) | `mutf7-mH.log` |

## AC map

| Q | Result | Evidence |
|---|--------|----------|
| Q1 infc on 26.3 | PASS | 1548 OK at `4495be7b`; 1558 OK at `f7cce5d1`; image matches head |
| Q2 no loosened assertion | PASS (sample) | mutants above each kill their tests; D-1 probe shows the test-plan expectation was right and the product was fixed, not the case |
| Q3 snapshot path proof | PASS | plant no-op RED 7 (`4495be7b`); no-op restore m2 RED 9 (`f7cce5d1`) |
| Q4 headless render | PASS | second light RED; e2e `query_screenshot` OK; TC-06 render cases PASS in UAT (TC-06-12: render AA follows the preference; native viewport also has no AA when unset, `Gui/Multisample.cpp:114`) |
| Q5 sweeps | PASS | 29/29, 14/14 on both images |
| Q6 pins | PASS | 3 pin + 1 canary break-once RED |
| Q7 re-capture | PASS with doc finding F-1 | numeric diff `3f57b741..4495be7b`: only sha/run_id/date/version labels and 4 `;:H<hex>` entity tags changed; no geometry value. F-1: `build-14-3b.md` re-capture table rows for entity tags and validator shas are stale (round-1 values; files at head are right, `check_provenance OK`) |
| Q8 row 13 | PASS (indirect) | host tests for `fcb_py.sh`, watchdog userdir pass at `36079e14`/`f7cce5d1`; UAT watchdog ran in the container each phase (exit 0) |
| Q9 host gates | PASS | table above |
| Q10 full UAT | PASS | 285 scenarios, each graded with a cause class; no `verify_state` other than `satisfied` left without a grade (section UAT) |
| Q11 CI | NOT RUN | no push (leader) |
| Q12 no host FreeCAD; reference untouched | PASS | `pgrep -fil freecad` empty at start and end; host FreeCAD profile has no file newer than the base commit time; `sherpa-pico-sensor.FCStd` mtime Dec 8 15:57, blob `22a413e8…` = HEAD blob. The drawer fixture was a host `cp` (leader-approved), sha256 equal to its source, git-ignored, deleted at run end |

## UAT (Q10)

Run `tests/uat/run/2026-12-09-s14-3b-uat-r1/`, per-scenario verdicts in `report.md`, case fixes and
lead regrades in `lead-notes.md`. Phases P1-P14 ran on the `4495be7b` image; RR1/RR2 reran the fixed
cases and the D-1/D-2 cases on the `f7cce5d1` image (selective rerun, recorded in `RUN-CONTEXT.md` and
`report.md`). Each phase was one fresh UAT Runner subagent (model sonnet, effort low); the runner
scripted phase R0 drew seed 2276065224, R0b seed 331533412.

Runner sessions (phase file = session record): R0, R0b, P1, P2, P3, P3b (P3 skipped 6 ids; rerun
by a fresh session), P4 … P14, RR1, RR2. Agent ids are in this session's task list.

### Tally (final)

| Gate | Scenarios | PASS | FAIL | NOT RUN | BLOCKED | Expected-fail |
|------|-----------|------|------|---------|---------|---------------|
| Gate 1 TC-01..TC-14 | 255 | 249 | 3 | 2 | 1 | - |
| P0 (Critical) of Gate 1 | 174 | 171 | 1 (TC-10-12, D-5) | 1 (TC-08-21) | 1 (TC-06-11) | - |
| P1 (High) of Gate 1 | 67 | 65 (97 %) | 2 (TC-12-09 D-3, TC-14-13 case) | - | - | - |
| TC-15..TC-21 | 25 | 23 | 1 (TC-16-04, D-4) | 1 (TC-16-05) | - | - |
| Gate 2 TC-99 | 5 | - | - | - | - | 5 fail as documented, no promotion |

Gate 1 is not green by the plan's rule (P0 100 %): the one P0 FAIL is D-5, a duplicated log line,
routed to 14.4 by the leader.

### Non-PASS cases

| Case | Final | Cause class | Evidence |
|------|-------|-------------|----------|
| TC-02-13 | NOT RUN | harness limit: no colour-emoji font in the image (U+1F527 tofu; CJK fine) | `phase-P2.md`, `tc-02-13-unicode.png` |
| TC-06-11 | BLOCKED | conditional: no host reports `render=none` | `phase-P6.md` |
| TC-08-21 | NOT RUN (one Then) | harness limit: no route leaves a GUI transaction open from `script_exec`; other Thens met | `phase-P8.md` |
| TC-10-12 | FAIL | product D-5 (to 14.4): `exits and frees port 8765` logged twice | `phase-RR2.md`, `tc-10-12-rr-client.txt` |
| TC-12-09 | FAIL | product D-3 (to 14.4) | `phase-P12.md`, `s14-3b-verify/probe_modal.py`, `.log` |
| TC-14-13 | FAIL | test-case defect: `box-10-20-30` never makes the width bind without an MDI scrollbar in the 1600 x 949 window (640 px: ratio 1.01 with scrollbar; 800 px: 0.95 = before); needs a wide model | `phase-RR2.md`, `tc-14-13-rr-after*.png` |
| TC-16-04 | FAIL | product D-4 (to 14.9) | `tc-16-04-rr-before.png`, `-after.png` |
| TC-16-05 | NOT RUN | harness limit: absolute timing under Rosetta, median overhead 10.24 s vs 10 s, repeat 9.60 s | `phase-RR2.md` |

Lead regrades (reason in `lead-notes.md`): TC-06-12 PASS (the "smooth viewport" was the driver's
1600 -> 1568 px rescale; a native `xwd` grab shows edge 247/0/155 with the key unset, same as the
render); TC-02-08, TC-05-16, TC-13-03, TC-13-09 PASS on the rerun captures after correcting my own
case rewrites. Lead read: every R0 FAIL capture, the R0 review sample, and the captures behind every
phase FAIL and regrade.

### UAT case files edited (not committed by me; part of them were swept into `36079e14` by the builder)

`tests/uat/APPENDIX-B-environment-setup.md` (H1 version 26.3.0), `test-plan.md` (tool count 55/56),
`scenarios/tc-03-20.json`, `tc-04-18.json`, `tc-05-08.json`, and testcases TC-01 (03, 05, 11),
TC-02 (08), TC-03 (20, Preconditions count), TC-04 (Preconditions count), TC-05 (07, 08, 16), TC-06 (12),
TC-07 (16), TC-08 (17, 19), TC-09 (23), TC-10 (count), TC-11 (01/02 counts, 03, 04), TC-13
(Preconditions hidden fixture, 03, 09, 14), TC-14 (13), TC-18 (03d), TC-99 (count). Each fix cites
code, a FreeCAD source line or a decision (table in `lead-notes.md`). Main causes: FreeCAD 26.3
behaviour (UndoMode ignored, `Origin-Point` label, stored `Visibility` honoured, abort always restores,
edge names kept), decision note 017 (support-following move excused), and catalog growth since the
cases were written (55 typed tools, 26 gated).

## Defect reports

**D-1 (High, 26.3 regression) — FIXED at `03208e46`/`f9f0ec30`, verified.** `sketch_set_datum` on a
point-to-point `Distance` with -5 mm returned OK and committed a sketch whose two centres collapsed
(TC-03-15). Plain 26.3 probe (`s14-3b-verify/probe_negdist.py`, `.log`): `setDatum` accepted, `solve()`
0, centre distance 9.4e-16. On 1.1.4 the same call rolled back. Rerun RR1: INVALID_INPUT before the
transaction; mutants mD and mC RED.

**D-2 (Medium, made visible by 26.3) — FIXED at `f7cce5d1`, verified.** Pad/pocket/revolve left the
profile sketch visible; 26.3 draws a closed sketch filled, so a through pocket looked closed
(TC-04-05, `tc-04-05-after.png`). Rerun RR1: no sketch drawn after pad, pocket, revolve
(TC-04-04/06/15 look captures); mutant mH RED.

**D-3 (High for Epic 14, cause unproven) — OPEN, routed to 14.4.** While the modal Preferences
dialog is up, `query_tree_summary` is not served: `TIMEOUT: listener read timed out` after 130.11 s
(budget 30 s); the only bound is `adapters/rpc_client.py:38` `_DEFAULT_READ_TIMEOUT_S = 130.0`.
Windows/1.1.4 runs answered in 0.08-0.16 s. Probe kept: `s14-3b-verify/probe_modal.py`, `.log`.

**D-4 (Medium) — OPEN, routed to 14.9.** After a failed edit on the drawer copy rolls back by proof
(`rolled_back_verified`, `changed: []`, 3D view identical), the Model tree is expanded and scrolled,
selection moves to `rear_vents`, title shows `*` (TC-16-04).

**D-5 (Low) — OPEN, routed to 14.4.** The proxy writes `FreeCAD pid N has exited; the MCP proxy exits
and frees port 8765` twice in `mcp-proxy.log` (file logger and stderr handler into one file) (TC-10-12).

## Other findings

- F-1 (doc, low): `build-14-3b.md` re-capture table is stale for the 4 entity tags and 4 validator shas (Q7).
- F-2 (harness): `scripts/automation/fcb_cua.sh` and `fcb_py.sh` do not run on this macOS host (bash 3.2, mode 644); UAT used the MCP `cua-driver-docker` and `docker exec … fcb-py` instead.
- F-3 (harness): FreeCAD 26.3 shows a floating "Start Part / New Body" task panel over the top right of the 3D view; it hides part of some subjects (TC-04-12, TC-07-11/20); no verdict changed.
- F-4 (harness): `cua-driver` window captures are rescaled 1600 -> 1568 px and can lag one frame after a fit; edge-quality checks need a native grab.
- F-5 (doc, low): test-plan §3 rule 5 and several Preconditions still say goldens open hidden; on 26.3 `box-10-20-30` opens visible (Show All stays harmless).
- F-6 (process): commit `36079e14` swept the verifier's uncommitted run folders and case fixes into the builder's commit mid-run.
- Weak evidence: in P10/P11 some `before.png` files were copies of an earlier scenario's capture (same untouched state); later phases were told to capture per scenario.

## End state

Container `fcb-desktop` up on the `f7cce5d1` image, FreeCAD pid 3837 started by `fcb-freecad start`
(no env), healthz `freecad_pid` 3837, 0 documents open, no dialog. No process of mine running. Drawer
copies deleted.

## CI (Q11)

Push `origin/feat/gui-responsiveness` @ `3e2142b0`. One run for the push: workflow `ci`, run 48414723870
(watched in the background with `gh run watch --exit-status`; usual duration 7-8 min). **Conclusion: failure. Q11 FAIL.**

| Job | Result | Time |
|-----|--------|------|
| arch-checks | success | 21:56:33-21:59:15Z |
| render | success | 21:56:33-22:01:37Z |
| headless (26.3, 3.11) | **failure** | 21:56:33-22:01:39Z |
| g0-verdict | skipped (needs headless) | - |

Failing step: `In-FreeCAD suite (stdlib unittest, one process)`: `Ran 1558 tests in 211.972s`,
`FAILED (errors=1, skipped=28)`. The one error:
`ERROR: test_should_render_a_link_like_its_target_at_the_link_placement (infc.test_screenshot.ShapeSubgraphTest)` ->
`freecad_buddy.adapters.render_probe.RenderError: no display server: DISPLAY, WAYLAND_DISPLAY and QT_QPA_PLATFORM are all unset`
(`tests/infc/test_screenshot.py:1110` via `_render_png` `:1089`, `render_probe.py:258`).

Cause: test defect. The link render test (added in `43291a79`) has no `_render_available()` skip
(`tests/infc/test_screenshot.py:33`), unlike the other render tests, so on the headless leg (no display)
it errors instead of skipping. It passed in `fcb-desktop` because the container has a display. Product
code is not implicated. Fix: guard the test (or its class) with the same `_render_available()` skip; the
`render` leg already runs it with a display. No canary run was triggered by this push.

### CI run 2 (after the leader's test guard)

Push `66e8d77b`, workflow `ci`, run 48415948072 (background watch). **Conclusion: failure. Q11 still FAIL.**

| Job | Result | Time |
|-----|--------|------|
| arch-checks | success | 22:03:14-22:05:56Z |
| render | success | 22:03:14-22:08:00Z |
| headless (26.3, 3.11) | **failure** | 22:03:14-22:09:01Z |
| g0-verdict | skipped (needs headless) | - |

The In-FreeCAD step now passes: `Ran 1558 tests in 133.662s`, `OK (skipped=29)`. The next step,
`Two-process headless host (stdio end to end, import probes)`, fails: `1 failed, 20 passed, 1 skipped`;
`FAILED tests/external/test_headless_two_process.py::test_should_hold_no_mcp_when_the_worker_has_built_its_registry - subprocess.CalledProcessError: ... returned non-zero exit status 1`.
The probe (`_WORKER_PROBE`, `tests/external/test_headless_two_process.py:795-801`) runs the conda 26.3
Python: `worker.verify_freecad_importable()` then `worker.build_registry(...)`, and exits 1. The
child's stderr is captured but not printed (`_probe_modules`, `:805-809`, `check=True`), so the
cause is NOT proven from the log. This step never ran in CI run 1 (the In-FreeCAD step failed first),
and it is skipped on the macOS host ("this interpreter can import FreeCAD"), so it is a first-time
26.3 conda failure. Not reproduced by me: the leader closed the container to this story. Next step for
the owner: print `result.stderr` on failure, or run the probe under an interpreter that imports
FreeCAD 26.3 (`fcb-py` in `fcb-desktop`).
