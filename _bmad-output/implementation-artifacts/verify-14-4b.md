# Verify 14.4b: no nested bridge call; refuse while a timed-out call runs

Verifier: claude-opus-5-5, effort medium. Date 2026-12-11.
Branch `feat/gui-responsiveness-14-4b`, base `6faad525`. First pass at head `dbb0cc97` (code `2d5851f7`), §1–§6. Final pass at head `4ab89c3e` (RT-1), §6b. The verdict (§8) is at `4ab89c3e`.
Quality bar: `quality-bar-14-4b.md` (Q1–Q7).

## 1. Build and environment

- `uv run python scripts/build_addon.py --release`, then `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f tests/close-loop/docker/compose.yaml up -d --build`, then `docker exec -u cua fcb-desktop fcb-freecad start`.
- First `fcb-freecad start` ran before the XFCE session was up: `/tmp/freecad.log` showed `no Qt platform plugin could be initialized`. A second `fcb-freecad start` worked. Healthz: `{"service":"freecad-buddy-mcp-proxy","freecad_pid":585,...}`. FreeCAD 26.3.0.
- Installed addon equals head: SHA-256 of `marshal.py`, `pump.py`, `rpc_proxy.py`, `rpc_listener.py` in `~/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy/` equal `git show 2d5851f7:...`. The proxy venv copy of `rpc_proxy.py` holds `earlier_call_running`.
- Host gates ran in an export: `git archive dbb0cc97 | tar -x -C <scratchpad>/export`, `PYTHONPATH=<export>/src`, `uv run --project <repo> --no-sync`. Import path checked: `freecad_buddy.__file__` is in the export.

## 2. Gates

| Gate | Command | Result |
|------|---------|--------|
| ruff check | `ruff check .` (export) | `All checks passed!` |
| ruff format | `ruff format --check src <5 story test files>` | Story files clean. 3 files would reformat: `contracts/fingerprint.py`, `hosts/gui_addon/bootstrap.py`, `usecases/sketches.py`. None is in the story diff (`git diff 6faad525 2d5851f7` does not touch them). Not a story defect. |
| scripts | `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | all rc=0 |
| external | `pytest tests/external -q` (export) | `15 failed, 2259 passed, 6 skipped`. The 15 = 13 `test_fcb_cua_wrapper.py` + 2 `test_fcb_py_wrapper.py`, the known host failures (`plan-epic-14.md` Appendix A). |
| infc (full) | `docker exec -u cua fcb-desktop fcb-py /repo/tests/uat/run/2026-12-11-s14-4b-infc/run_all.py` | `Ran 1643 tests in 158.864s` `OK (skipped=1)` |
| e2e sweep | `uv run python scripts/automation/run_mcp_e2e.py` | `29/29 checks passed` |
| edge sweep | `uv run python scripts/automation/run_mcp_edge_cases.py` | `14/14 edge checks passed` |

No `freecad-buddy-workdir/` was left in the repo root.

## 3. Falsification (mutants)

Mutants made in copies of the export (`<scratchpad>/mut/<M>`), one change each, asserted to apply once. External: 10 related test files (`test_call_queue`, `test_call_progress`, `test_gui_pump_queue`, `test_marshal_self_submit`, `test_marshal_busy`, `test_rpc_client`, `test_rpc_listener`, `test_run_read_margin`, `test_headless_two_process`, `test_mcp_surface`). Baseline on the export: `263 passed, 4 skipped`. Infc: `tests/infc/test_bridge_reentry.py` in the container at `/tmp/fcb-verify-144b/<M>` with a runner that loads `freecad_buddy` from that copy (checked: `freecad_buddy from /tmp/fcb-verify-144b/<M>/src/...`). Baseline infc: 2 tests OK in 1.1 s.

| Mutant | Change | External | Infc |
|--------|--------|----------|------|
| M1 marshal submits while a timed-out call runs | `raise MarshalBusy(...)` → `pass` (`marshal.py`) | RED, 5 failed (`test_marshal_busy` ×3, `test_rpc_listener` ×2) | RED, bounded: `BridgeReentryTest` FAIL in 26.9 s, `the main-thread stand-in is stuck: H1 freeze`; first reply `TIMEOUT` |
| M2 pump runs a nested `_CallEvent` | `if self._running:` → `if False:` (`pump.py`) | RED, 1 failed (`test_Should_run_the_nested_call_after_the_outer_returns...`) | RED: `RealQtPumpTest` `['outer-start', 'inner', 'outer-end'] != ['outer-start', 'outer-end', 'inner']` |
| M3 pump drops its queue after a raising call | inner `try/except` around `run()` removed | RED, 2 failed (`...When_the_outer_call_raises`, `...When_a_queued_call_raises`) | GREEN (infc does not cover it; external does) |
| M4 listener busy marks the doc suspect | `self._mark_suspect(doc)` added to the `except MarshalBusy` branch (`rpc_listener.py`) | RED, 1 failed (`test_Should_not_mark_the_document_suspect_When_a_mutation_is_refused_as_busy`) | — |
| M5 busy without `started: false` | `bridge_busy_envelope` data `{"started": False}` → `{}` (`rpc_client.py`) | RED, 7 failed | — |
| M6 proxy counts a listener busy toward the hung hint | `if detail.get("data", {}).get("earlier_call_running"):` → `if False:` (`rpc_proxy.py`) | RED, 1 failed (`test_Should_not_name_a_hung_freecad_When_the_listener_refuses_calls_as_busy`) | — |

All six mutants are caught. The M1 freeze is bounded (fails in under 30 s, no hang).

## 4. Q1 independent repro (container GUI bridge)

Reference COPY `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd` copied to `/tmp/fcb-h1/bench.FCStd` in the container (SHA-256 `1db4d535...`, equal on both sides). The original reference was not opened. Driver `tests/uat/run/2026-12-11-s14-4b-verify/drive.py` through `freecad-buddy-docker` (`http://127.0.0.1:18765/mcp`): `document_open`, `feature_set_parameters` `sensor_parameters.leg_bottom_left_minus_x = 31.2 mm` with `recompute: true`, then `document_list` at once and every 10 s until `OK`, then `query_tree_summary`, `document_list`, `document_close`, `document_list`. `procmon.sh` sampled the FreeCAD main thread (tid 585) every 5 s.

| Step | Run 1 (`drive-run1.log`) | Run 2 (`drive-run2.log`) |
|------|-----------------|-----------------|
| `document_open` | OK 9.65 s | OK 10.97 s |
| edit | `TIMEOUT` 125.18 s, `listener read timed out`, `maybe_still_running: true` | `TIMEOUT` 125.14 s, same |
| calls during the long edit | 6 × `bridge.busy`, `{"started": false, "earlier_call_running": true}`, "An earlier call is still running in FreeCAD. This call was not started." | 4 × `bridge.busy` `{"started": false}` from the proxy handshake ("FreeCAD did not answer the handshake within 5 s"; polls 3–4 add "FreeCAD may be hung, or busy with an earlier call"), then 3 × `bridge.busy` `{"started": false, "earlier_call_running": true}` |
| first OK after the edit | `document_list` OK 0.10 s at 210 s | `document_list` OK 0.08 s at 232 s |
| later calls | `query_tree_summary` answered 0.33 s; `document_list` OK; `document_close` OK; `document_list` OK | same (0.83 s, OK, OK, OK) |
| main thread (`proc-run*.txt`) | `R`, utime 2597 → 20571 during the edit; `S` (`ppoll`, idle) after: `proc-run1-after.txt` | `R`, utime 20745 → 43159; `S` `__arm64_sys_ppoll` at 19:15:37Z |

Before the fix, the same steps froze FreeCAD: main thread `S futex_wait`, utime frozen, every later call `TIMEOUT` (`investigate-h1.md` §2). Here the main thread kept running and went idle, and every later call answered.

Visual (`cua-driver-docker`, pid 585, window 46137433):
- `verify_state` window exists + element `File` exists: `satisfied` after run 1 and after run 2.
- `after-run1.png`, `after-run2.png` read: window drawn, menus and three toolbar rows drawn, Model tree empty, Start tab with the first-run "Welcome to FreeCAD" panel, no modal, no document open. Title `FreeCAD 26.3.0`.
- `/tmp/freecad.log`: 0 `Traceback`. `addon.log`: 0 `ERROR`/`Traceback`, no `a bridge call raised`.

## 5. AC map

| Q | Verdict | Evidence |
|---|---------|----------|
| Q1 | PASS | §4 two runs; infc `BridgeReentryTest` GREEN at head, RED bounded under M1 |
| Q2 | PASS | `test_marshal_busy` (5), `test_rpc_listener` busy tests; M1, M5 red; repro message and `started: false`; calls accepted after the long call |
| Q3 | PASS | `test_gui_pump_queue` (5), infc `RealQtPumpTest`; M2, M3 red |
| Q4 | PASS | no `RLock` in the diff or in `src` at `2d5851f7`; no `contracts/` change (`check_status_vocab` OK); audit pair asserted in `test_Should_refuse_with_bridge_busy_and_write_audit...`; M4 red |
| Q5 | PASS | full external, sweeps 29/29 and 14/14; `test_call_queue`; M6 red; run 2 shows the 14.4 handshake refusal and hint still work |
| Q6 | PASS | §2 |
| Q7 | PASS | FreeCAD ran only in `fcb-desktop`; repro used the copy; no py-spy |

## 6. UAT regression (TC-10)

Fresh UAT Runner subagent (sonnet, effort low), H1 legs through `$FCB_PYTHON`, GUI capture through `cua-driver-docker`. Evidence and runner report: `tests/uat/run/2026-12-11-s14-4b-uat-r1/` (`REPORT.md`, `evidence/`).

| TC | Grade | Detail | Cause class |
|----|-------|--------|-------------|
| TC-10-03 second client refused busy | PASS | client B `-32000 bridge busy: another client session is active` in 0.21 s, then closed; client C `auth failed`; `document_list` OK; before/after PNGs same framed box | — |
| TC-10-05 long op does not starve the listener | PASS | `preview_dry_run` OK after 136.1 s (workload tuned from 130 to 100 spheres; the 130 try hit its 180 s budget, kept as `tc-10-05-attempt1-n130-*`); next `document_list` OK; no `FCB_TMP_prev_*` left; PNGs byte-identical | — |
| TC-10-07 budget overrun quarantines the H1 session | FAIL | 75 s `script_exec` returned `OK` in 75.05 s; TC expects `TIMEOUT` at 30–31 s. Three `query_object` on E OK. | Test case stale: the TC assumes a 30 s `script_exec` budget, but `DEFAULT_TIMEOUT_S = 120.0` (`usecases/script_exec.py:66`) since Story 14.4 (`05d956f9`), already at base `6faad525`. Not a 14.4b regression. Fix: TC passes `timeout_s: 30` or a body over 120 s. |
| TC-10-08 timed-out mutation leaves doc suspect | NOT RUN | depends on TC-10-07's timed-out call | — |

### Rerun r2 after the test-case fix

`tests/uat/testcases/TC-10-concurrency-timeout-and-quarantine.md`: TC-10-07 and TC-10-10 `script_exec` calls now pass `timeout_s: 30` (TC-10-10 had the same stale 30 s budget). Fresh UAT Runner (sonnet, effort low), code `dbb0cc97`, evidence `tests/uat/run/2026-12-11-s14-4b-uat-r2/`.

| TC | Grade | Detail |
|----|-------|--------|
| TC-10-07 | PASS | `TIMEOUT` at 30.06 s, `marshal_timeout: true`, `maybe_still_running: true`, message matched; worker CPU 45 s → 50 s in 3 s (not preempted); probe 1 (0.12 s) `TIMEOUT` `quarantined: true`, no `marshal_timeout`, "not dispatched: the session is quarantined ..."; probe 2 at 65.16 s `WORKER_CRASHED` "has run past twice its 30 s budget ... restart the headless host", worker still alive; probe 3 at 85.18 s `OK`; audit `script_exec` `TIMEOUT` line present |
| TC-10-08 | PASS (one deviation) | mutation on D `INVALID_INPUT` "document-suspect: a prior call timed out on this document and its body may still be running; run a query_* read to confirm the document still responds before mutating"; no D marker; audit `INVALID_INPUT` line; E `OK` with marker; `grep -c document-suspect` in `gui_external/entry.py` = 0. Deviation: no `tc-10-08-before.png`; `tc-10-07-after2.png` (byte-identical to `tc-10-08-after.png`) serves as the baseline |

Visual, read by the verifier: `tc-10-07-before.png` shows `sphere-r10` with the navigation cube at TOP; `tc-10-07-after.png` shows the same sphere whole, cube isometric, window live, no modal, no "Not Responding". The camera change is from the Given's `view_fit_viewport`, which orients isometric first (`usecases/view_fit.py:128-132`); the before capture came before that view was drawn. The H1 host is a separate process and cannot move the GUI camera; `after.png`, `after2.png` and `tc-10-08-after.png` are identical. Not a defect.

Harness note N4: `scripts/automation/fcb_py.sh` under macOS bash 3.2 mangled `FREECAD_BUDDY_AUDIT_LOG`; the audit file landed at `/home/cua/\/repo\/tests/...` in the container and the runner copied it into `evidence/`. Same root as the known `fcb_py` wrapper failures (Appendix A).

The verifier checked the TC-10-07 cause: `git show 6faad525:src/freecad_buddy/usecases/script_exec.py` line 66 holds `DEFAULT_TIMEOUT_S = 120.0`. After the run: no H1 process in the container; `document_list` returns `0 open document(s).`; healthz `freecad_pid` 585.

## 6b. Final pass at `4ab89c3e` (RT-1)

RT-1 diff `dbb0cc97..4ab89c3e`: `marshal.py` (`MarshalBusy` carries `running_s`, `budget_s`), `rpc_dispatch.py` (`busy_envelope(running_s, budget_s)`; past `2 * budget_s` the message adds "FreeCAD may be hung. Restart it if this continues."), `rpc_listener.py` (passes both), plus tests in `test_call_queue.py`, `test_marshal_busy.py`, `test_rpc_listener.py`.

| Gate | Result |
|------|--------|
| Rebuild | `build_addon.py --release`; `compose up -d --build`; `fcb-freecad start` after `xfce4-session` was up. Healthz `freecad_pid` 465. SHA-256 of installed `marshal.py`, `rpc_dispatch.py`, `rpc_listener.py` equal `git show 4ab89c3e:...` |
| ruff check / format (6 touched files) | `All checks passed!` / `6 files already formatted` |
| 5 scripts | all rc=0 |
| external (export of `4ab89c3e`) | `15 failed, 2263 passed, 6 skipped`; the 15 = 13 `test_fcb_cua_wrapper.py` + 2 `test_fcb_py_wrapper.py` (Appendix A) |
| full infc (container, includes `test_bridge_reentry.py`) | `Ran 1643 tests in 156.694s` `OK (skipped=1)` |
| `run_mcp_e2e.py` / `run_mcp_edge_cases.py` | `29/29 checks passed` / `14/14 edge checks passed` |

Mutants (export copies; baseline on 6 related files `143 passed`):

| Mutant | Change | Result |
|--------|--------|--------|
| M7 remove the age hint | `hung = ... running_s > 2 * budget_s` → `hung = False` | RED, 3 failed (`test_Should_name_a_hung_freecad_When_the_earlier_call_has_run_past_twice_its_budget`, `..._only_past_twice_the_budget_When_building_the_busy_envelope`, `..._When_the_timed_out_call_has_run_past_twice_its_budget`) |
| M8 threshold 1x | `running_s > 2 * budget_s` → `running_s > budget_s` | RED, 3 failed (incl. `test_Should_not_name_a_hung_freecad_When_the_earlier_call_is_within_twice_its_budget`) |
| M9 age without the budget | `running_s=self._abandoned_budget_s + time.monotonic() - self._abandoned_at` → `time.monotonic() - self._abandoned_at` | RED, 3 failed (incl. `test_Should_report_how_long_the_abandoned_call_has_run_When_a_call_is_refused`) |

Live hint check (`tests/uat/run/2026-12-11-s14-4b-verify/live_hint.py`, log `live-hint.log`), GUI bridge: `script_exec` `timeout_s: 5`, body `time.sleep(20)`:

```
[  5.98] script_exec: 5.05s status=TIMEOUT ... {"marshal_timeout": true, "maybe_still_running": true}
[ 10.20] document_list: bridge.busy {"started": false, "earlier_call_running": true, "running_s": 9.2, "budget_s": 5.0}   (no hint)
[ 12.30] document_list: bridge.busy {... "running_s": 11.3, "budget_s": 5.0} ... The earlier call has run 11 s, past twice its 5 s budget: FreeCAD may be hung. Restart it if this continues.
[ 22.67] document_list: 0.08s status=OK
```

`document_close` on the script document then returned `INVALID_INPUT` `document-suspect` (correct: the timed-out `script_exec` is a mutation). A `query_tree_summary` read cleared it; `document_close` OK; `document_list` `0 open document(s).`

H1 repro run 3 at `4ab89c3e` (`drive-run3-4ab89c3e.log`, `proc-run3.txt`): edit `TIMEOUT` 125.20 s; 1 proxy handshake `bridge.busy`, then 5 × listener `bridge.busy` with `running_s` 131.7 → 179.4, `budget_s` 120.0, no hung hint (below 240 s, correct); `document_list` OK at 211 s; `query_tree_summary`, `document_close`, `document_list` answered. Main thread utime 856 → 21003, ends `S` `__arm64_sys_ppoll`. `verify_state` (pid 465, window 44040281) `satisfied`; `after-run3-4ab89c3e.png` read: window drawn, menus and toolbars, empty Model tree, Start tab welcome panel, no modal. `/tmp/freecad.log` 0 `Traceback`; `addon.log` 0 `ERROR`/`Traceback`.

UAT r3, TC-10-10 (fresh UAT Runner, sonnet, effort low; evidence `tests/uat/run/2026-12-11-s14-4b-uat-r3/`): PASS with one deviation. `script_exec` (40 s body, `timeout_s: 30`) `TIMEOUT` at 30.1 s with "the document is now suspect: do not blind-retry, run a query_* read first to confirm the document still responds"; audit: one `before` and one `after` (`TIMEOUT`) for digest `d7a1ed06`, no second dispatch; `query_tree_summary` "OK: 2 objects, 2 shown. Box, LateBox"; fingerprints differ (body landed). Deviation: the manual retry re-issued a no-op `script_exec` (OK), not the 40 s body. Verifier read `tc-10-10-after.png`: `tc-10-10-F` with `Box` and exactly one small `LateBox`, not doubled; window live. The TC's line reference `mcp_server.py:199` was stale; the verifier changed it to `mcp_server.py:233` (uncommitted).

## 7. Defects and notes

- No defect in the story code.
- Note N1 (not a 14.4b defect): in run 2 the first four polls got the proxy handshake refusal, not the listener refusal. The main thread held the GIL in the recompute, so the listener thread could not answer the 5 s handshake. After 3 in a row the proxy adds "FreeCAD may be hung, or busy with an earlier call; restart it if this continues." The wording names both causes, so it is not false. It is 14.4 behaviour, unchanged here. Which refusal a client gets depends on timing.
- Note N2: the first `fcb-freecad start` after `compose up` can race the XFCE session start. A second start works.
- Defect D1 (test case, from Story 14.4): TC-10-07 and TC-10-10 assumed a 30 s `script_exec` budget; the code default is 120 s. Fixed in the test case by the verifier (uncommitted); r2 PASS. See §6.
- Note N3: 3 pre-existing `ruff format` differences outside the story diff (§2).

## 8. Verdict

PASS at `4ab89c3e`. Q1–Q7 met. H1 is gone: three repro runs on the reference copy (two at `dbb0cc97`, one at `4ab89c3e`) kept FreeCAD running; calls during the long edit got `bridge.busy` `started: false`; the first call after the edit was OK. RT-1 works live: the busy answer carries `running_s` and `budget_s` and names a possibly hung FreeCAD only past twice the budget. All nine mutants turn a test red; the H1 mutant fails bounded in 27 s. Gates green (known host failures only). UAT: TC-10-03, TC-10-05, TC-10-07, TC-10-08, TC-10-10 PASS (TC-10-08 and TC-10-10 with one minor deviation each).

D1 (stale 30 s `script_exec` budget in TC-10-07 and TC-10-10) and the stale `mcp_server.py:199` reference are fixed in the test case file, uncommitted.

## 9. Verified and not verified

- Verified: every row above, from a run, a diff or a screenshot read by the verifier.
- Not verified: a call posted during a pump that the user starts from the GUI (File > Open, a GUI recompute): the pump guard does not track it (spec defers it). The real Qt `processEvents` path in the GUI reaching the pump queue: in the repro the marshal refusal stops the second call before it is posted, so the pump queue is reached only in the infc and external tests.

## 10. State left

Container `fcb-desktop` running (rebuilt at `4ab89c3e`), FreeCAD pid 465 started, no open document. Mutant copies at `/tmp/fcb-verify-144b` removed. The repro copy stays at `/tmp/fcb-h1` in the container (`/tmp`, gone on container recreate). No verifier process running.
