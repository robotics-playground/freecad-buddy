---
title: 'Move CI, canary, UAT container and addon metadata to FreeCAD 26.3'
type: 'chore'
created: '2026-12-09'
status: 'done'
baseline_commit: '557364f1e033a97858e3b19e459f1a803d470ff8'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
  - '{project-root}/_bmad-output/implementation-artifacts/plan-epic-14.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** FreeCAD 1.1.x is pinned in the `fcb-desktop` UAT container (`1.1.4`), in user-data paths (`v1-1`) and in blocking CI, canary and `addon/package.xml`. AD-11 makes 26.3 the only supported build, and every later Epic 14 Story measures and runs UAT on it.

**Approach:** Move the UAT container to 26.3 and fix what the move breaks in the image and the paths (`v1-1` becomes `v26-3`, Qt AT-SPI rebuild, site packages). Record the 1.1.4 and 26.3 container infc baselines (record only). Story split (decision 11): CI/canary/`package.xml` pins with a pin test, the infc port to green, reference re-capture and the full UAT suite belong to Story 14.3b.

## Boundaries & Constraints

**Always:** FreeCAD runs only in `fcb-desktop` (never the host). The spine wins over design docs. Installed code wins over docs; mismatches go in the report. References are re-captured on 26.3 and the old value is recorded beside the new one. A failing 26.3 behaviour is fixed or recorded, never hidden by a loosened assertion.

**Never:** Edit `CLAUDE.md`, the spine, design docs, the SPEC folder, `sprint-status.yaml`, `docs/references/FreeCAD`, `tests/close-loop/check_harness.py`. Open or save the original reference FCStd. Push or merge. Touch `litellm` or `cua-vm`. Add a 1.1 compatibility path (1.1.x is unsupported). Ship an image without a readable widget tree.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Image pin | `Dockerfile` | 26.3 AppImage + SHA256; wrong digest fails the build | Build stops |
| User dir | Container FreeCAD 26.3 | Every `v1-1` path reads `v26-3`; discovery works | Wrong path = test fails |
| UAT smoke | `fcb-desktop` on 26.3 with AT-SPI Qt | `check_harness.py` passes; create doc + box, tree read + screenshot judged; `verify_state` `satisfied` only | Any other status = FAIL, with cause class |
| Timing | Copy of reference FCStd, VarSet change not read by the fuse, n>=3 per image | 26.3 image at least 5x faster than 1.1.4 image (research 32 s to 4.3 s); both absolute values reported; 4-5 s = reference only | Ratio below 5x = reported, not hidden |

</frozen-after-approval>

## Code Map

- (14.3b) `.github/workflows/ci.yml`, `canary.yml`, `addon/package.xml` -- pins move in Story 14.3b.
- `tests/close-loop/docker/Dockerfile:2,62-65,15-17,87-88` -- 26.3 AppImage `FreeCAD_26.3-Linux-x86_64.AppImage` (no `-py311`), SHA256 `e2028091...39b2`; AppImage Qt is **6.11.3** (was 6.8.3), Python **3.13.18**, numpy **2.5.3**. Qt rebuild: qtbase 6.11.3 sha256 `46de0710...8f8f`.
- `tests/close-loop/docker/swap-qt-gui.sh` -- symbol allow-list measured for 6.8.3; re-measure for 6.11.3.
- `tests/close-loop/docker/requirements-site.txt` -- numpy removal comment assumed numpy 1.26.4; AppImage now has numpy 2.5.3; hashes need cp313 wheels.
- `tests/close-loop/docker/bin/{fcb-freecad,fcb-py}`, `applications/fcb-freecad.desktop`, `tests/close-loop/README.md` -- "1.1.4" / "Python 3.11" text.
- `v1-1` paths: `scripts/automation/{fcb_py.sh,uat_watchdog.py,run_mcp_e2e.py}`, `src/freecad_buddy/adapters/rpc_client.py:43-60` (comments + versioned-dir scan), `tests/external/{test_fcb_py_wrapper,test_uat_runner_container,test_uat_watchdog,test_operator_settings,test_rpc_client}.py`, `tests/uat/{test-plan.md,APPENDIX-B-environment-setup.md,runner/README.md,probe/README.md}`, `README.md:44-96,263,311`.
- References with a version value: `benchmarks/g3/fault-injection/frames-reference.json` (`freecad_version 1.1.0`), `score_g3_validators.py` (accepts 1.1.x only), `benchmarks/g3/README.md`, G0 golden models and render baselines, `tests/uat/scenarios/*.json` + `testcases/*.md` (captured values, frames "FreeCAD 1.1.4"), `tests/uat/runner/{pixel,pixel_faults}.py` constants.
- `tests/external/test_parameters_contract.py` -- reserved-name list vs 26.3 lexer (one known failure).
- `tests/infc/` -- 38 modules; no baseline exists. `tests/infc/rollback_plant.py` assumes abort restores on 1.1.x (B7).

## Tasks & Acceptance

**Execution:**
- [x] Tag the 1.1.4 image; record the 1.1.4 infc baseline in it (before any image change).
- [x] `Dockerfile`, `swap-qt-gui.sh`, `requirements-site.txt`, `bin/*`, desktop file, `tests/close-loop/README.md` -- 26.3 image; build with `DOCKER_DEFAULT_PLATFORM=linux/amd64`. Qt 6.11.3 rebuild: on failure one bounded alternative, then stop and report.
- [x] 1.1.4 vs 26.3 VarSet timing on a copy, n>=3 per image.
- [x] `v1-1` to `v26-3` in code, scripts, tests and docs of the list above; no 1.1 path kept.
- [x] Record the 26.3 infc baseline (no fixes). Run e2e sweeps. UAT smoke with screenshot.
- [x] Write `build-14-3.md`; list CLAUDE.md lines naming 1.1.4 / Python 3.11; report spine "py3.11" vs AppImage 3.13; conda-forge Python-3.11 evidence for 14.3b.

**Acceptance Criteria:**
- Given the rebuilt container, when `query_capabilities` runs, then `freecad_version` starts `26.3` and `cua-driver-docker` reads the GUI tree and a screenshot.
- Given a wrong AppImage digest, when the image builds, then the build fails.
- Given the two images, when the VarSet timing runs, then the ratio and both absolute values are reported.
- Both infc baselines are recorded; no fix is made in this Story.
- Not in this Story (14.3b): pins in `ci.yml`, `canary.yml`, `package.xml` and their pin test; infc green; reference re-capture; full UAT suite; GitHub CI run.

## Implementation Notes

- 26.3 AppImage: Qt 6.11.3, Python 3.13.18, numpy 2.5.3, user dir `v26-3`, extracted tree needs `chmod -R a+rX` for user `cua`.
- Qt 6.11.3 rebuild worked first try. `swap-qt-gui.sh` allow-list grew by 19 `QVulkanDeviceFunctions` Vulkan 1.4 wrappers (no importer in the AppImage; positive control fired).
- Found by the e2e sweep: `import FreeCAD` on 26.3 deletes aliased module globals of `__main__` (`shim`, `confirm`, `view_fit`), so `python -m ...headless.worker` crashed. Fix: `worker.py` runs `run()` from the imported module copy.
- Evidence and numbers: `_bmad-output/implementation-artifacts/build-14-3.md`.

## Spec Change Log

## Review Triage Log

| # | Lens | Finding | Verdict | Route / evidence |
|---|------|---------|---------|------------------|
| 1 | blind, edge | `tests/close-loop/README.md` still says 1.1.4 / Qt 6.8.3 / Python 3.11 while the task is ticked | medium | patched: README moved to 26.3 |
| 2 | blind, edge | report claim "`git grep v1-1` no hit" false (`.knowledge-base` standards, `test_rpc_client.py:396` comment) | medium | patched: container path in `freecad-gui-e2e-harness.md`, comment fixed, report corrected; Windows host paths listed for 14.3b |
| 3 | blind, edge, gap | `swap-qt-gui.sh` wildcards accept unmeasured symbols | medium | patched: 19 names + COLRv1 name exact; regex negative check |
| 4 | blind | "no importer" measured only `.so` | false | first measurement included executables (`-perm -u+x`, 0 importers); comment now says libraries and executables |
| 5 | blind, gap, edge | no regression test for the `worker.py` `-m` fix | medium | patched: `tests/external/test_headless_worker_main.py` (stub FreeCAD with the same cleanup; fails on old guard) |
| 6 | blind | comment on the worker fix states an unverified mechanism | low | patched: comment cites `FreeCADInit.py` `Transient.cleanup` (read in `docs/references/FreeCAD`) |
| 7 | blind | `check_harness.py`, `docs/references/FreeCAD` edited in tree | false | both modified before the Story, not committed here; report states it |
| 8 | blind | `FineGrainedRecompute` proof is `GetBool` default | low | report wording corrected |
| 9 | blind, edge | bench: no reference hash, Rosetta caveat, unequal recompute counts | low | patched in report (hash, caveat, counts) |
| 10 | blind | baseline evidence: image id, runner tail, unique test names | medium | patched: image id, tails, `module.Class.method` names |
| 11 | blind | `fc114` tag drop vs open `export_multi_object` claim | low | claim settled by code (`exports.py:204-217` has no duplicate check); tag dropped |
| 12 | blind, edge, gap | version dir sort is lexicographic (`v26-10` < `v26-3`) | medium | fix round: numeric version-tuple sort at `rpc_client.py` and `uat_watchdog.py`; tests with `v26-10` fail on the old code |
| 13 | edge, gap | `fcb_py.sh` / `CONTAINER_ADDON` hard-code `v26-3` | low | defer: deferred-work |
| 14 | blind | README says "26.3.x" while 14.3b gaps remain; Windows/macOS path forms unmeasured | low | rejected: AD-11 makes 26.3 the supported build; unmeasured forms stated in report |
| 15 | blind | spec title stale | false | rejected: fix is a spec edit |
| 16 | edge | worker fix breaks "no fix in this Story" | low | rejected: the fix is needed for Q8 and reported |
| 17 | edge | bench script imports modules before `import FreeCAD` under plain Python | low | patched: invocation (`freecadcmd`) recorded in report |
| 18 | gap | `export_multi_object` stale expectation unproven | low | settled by code, see row 11 |

Fix diff 9a048181..6341a912 (lenses review-*-r2-s14-3, same models):

| # | Lens | Finding | Verdict | Route / evidence |
|---|------|---------|---------|------------------|
| 19 | edge, blind | watchdog glob `*` ranks a non-version sibling (`backup-2026`) above versions | medium | patched: glob `v*`; test adds `backup-2026`, red on the old glob |
| 20 | edge, blind | same digit tuple (`v26-3`, `v26-3-old`) leaves the pick to glob order | low | rejected: contrived name, fix adds a tie rule |
| 21 | blind | key duplicated in two files | low | rejected: the watchdog script is standalone (no `freecad_buddy` import); reason in report |
| 22 | blind | stale newer folder hides a live listener | medium | commits 882125f2 and the one after it: `_appdata_dirs()` lists every versioned folder and `_live_records` ranks the records of all of them by file time (the design says "newest file whose pid is alive"); test red on 6341a912 (`None`), green now |
| 23 | blind | tests miss the "newer folder without `freecad-buddy/`" and APPDATA/XDG branches | low | rejected: filter and branches pre-exist this change |
| 24 | blind | row 13 entry omits other hard-coded `v26-3` places | low | patched: entry lists them |
| 25 | blind | container image lacks the changed `rpc_client.py` | false | report states it; the container has one folder, behaviour equal |
| 26 | blind | r2 note has no output or counts; history not state | low | patched: report section rewritten as state with counts |
| 27 | gap | no-digit names sort last | low | rejected: `v*` glob plus a `freecad-buddy/` folder needed |

Fix diff 6341a912..882125f2 (lenses review-*-r3-s14-3, same models):

| # | Lens | Finding | Verdict | Route / evidence |
|---|------|---------|---------|------------------|
| 28 | gap, blind | no test where two folders hold live records; parametrized test asserts only `found[0]` | medium | patched: both-live test (newest file wins across folders), full-list assertion |
| 29 | edge | two live FreeCADs: folder-first order can pin the other FreeCAD; stale record with a reused pid in the newer folder is yielded first | medium | patched: records rank by file time across folders (the design rule), test red on 882125f2 |
| 30 | edge, blind | one `stat` error skips the whole folder | low | patched: per-file `stat` guard inside the scan |
| 31 | edge | dead-pid test can flake when the OS reuses `ended.pid` | low | patched: `pid_alive` patched, no real process |
| 32 | blind | walking every `v*` folder is a 1.1 compatibility path (Q5) | false | the old code already globbed `v*`; no 1.1 name is coded anywhere |
| 33 | blind | design text and docstrings say "newest file"; code ranked by folder | medium | superseded by row 29: code and design now agree; docstrings were already right |
| 34 | blind | macOS test edited here still fails on the host | low | patched: the test sets `sys.platform`; it passes on the host now |
| 35 | blind | list shape of the override / APPDATA / XDG branches untested | low | patched: parametrized test |
| 36 | blind | Q9 evidence misses the scripts checks | low | patched: report lists them |
| 37 | blind | no log line names the chosen folder | low | rejected: new logging surface for a case the pin already reports |
| 38 | edge | watchdog: stale newer workdir; `vbackup-2027` name | low | rejected: the watchdog runs in a container with one folder; name is contrived |
| 39 | blind | ledger wording (`unblock`, round labels) | low | patched |
| 40 | red team RT-1 | malformed record (list, null, pid >= 2**63) in an older folder makes `discover()` raise | medium | patched: `_live_records` skips a non-object record and a pid that makes `pid_alive` raise (80cc5e5e) |
| 41 | red team RT-2 | no test for the stat guard and the glob guard | low | patched: one test per guard; each mutant dies (80cc5e5e) |
| 42 | edge, blind | bool pid and deeply nested JSON (`RecursionError`) still escape or hide the live record | medium | patched: bool pid skipped as in the listener sweep; `RecursionError` caught (bef21858) |
| 43 | edge, blind | Windows: a pid above 0xFFFFFFFF makes ctypes raise, `pid_alive` answers True | medium | patched: `pid_alive` returns False above the DWORD range; test needs no Windows (d796c49f) |
| 44 | verification | `ValueError` clause has no test | low | patched: clause removed (unreachable) |
| 45 | edge | FIFO or large file named `rpc-*.json` blocks or fills memory on read | low | rejected: needs a hostile local writer; not an exception path; listener guards it, client does not; open for the leader |
| 46 | blind | live-pid record without valid host/port hides an older live listener | low | rejected: pre-existing `_connect` behaviour, not part of R4-1 |
| 47 | blind | `bootstrap.py:446` `pid_alive` on a healthz pid | note | closed by row 43 |

## Design Notes

The 26.3 AppImage differs from 1.1.4 in four ways that touch this Story: Qt 6.8.3 to 6.11.3, Python 3.11 to 3.13, numpy 1.26 to 2.5, user dir `v1-1` to `v26-3`.

## Verification

**Commands:**
- `uv run ruff check .` -- pass
- `uv run pytest tests/external -q` -- no new failure beyond the 18 listed (the `v1-1` ones may go away)
- `uv run python scripts/{check_imports,check_status_vocab,gen_schemas,check_provenance,check_skill_shape}.py` -- pass
- infc command (plan §3) in the container -- baseline numbers recorded

**Manual checks (if no CLI):**
- Screenshots from `cua-driver-docker` `get_window_state` read and judged.
