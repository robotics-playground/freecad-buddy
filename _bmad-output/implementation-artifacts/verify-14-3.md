# Verify report: Story 14.3 (FreeCAD 26.3 container move)

Verifier: verifier-14-3. Branch `feat/gui-responsiveness-14-3`. Base 557364f1.
SHA tested: **9a048181** (all gates below), **5f08692f** (§ Fix round) and final head **7d1409e2** (code head d796c49f; § Round 4). Final verdict: **PASS**, with one low test gap V-2 (§ Verdict at 7d1409e2).
Quality bar: `quality-bar-14-3.md` (Q1–Q11). Builder report: `build-14-3.md`.
Container: `fcb-desktop:local`, image id `d078e6f39797`, FreeCAD 26.3.0.

## Where each gate ran

- Host gates: in an exported copy of 9a048181 (`git archive 9a048181 | tar -x`, own `.venv` by `uv sync --frozen --all-extras`). The main tree held the builder's uncommitted fix round, so it was not used for host gates.
- `check_harness.py` and `run_mcp_e2e.py`: main tree (the user's uncommitted Rosetta fix in `check_harness.py` is needed; `run_mcp_e2e.py` was unchanged against 9a048181).
- infc: container, `/repo` = main tree (read-only mount). At run time the main tree differed from 9a048181 only in `rpc_client.py` comments/sort, `uat_watchdog.py`, two host tests and docs. The infc suite does not exercise those.

## Commands and counts

| Gate | Command | Result |
| --- | --- | --- |
| ruff | `uv run ruff check .` | rc 0, `All checks passed!` |
| scripts | `check_imports.py`, `check_status_vocab.py`, `gen_schemas.py --check`, `check_provenance.py`, `check_skill_shape.py` | each rc 0 (`... OK`) |
| host pytest | `uv run pytest tests/external -q -p no:cacheprovider -rf` | **16 failed, 2109 passed, 6 skipped**. Failures: 13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`, 1 `test_rpc_client::test_Should_find_the_versioned_freecad_dir_When_no_appdata_variable_is_set`. All 16 are in plan Appendix A. No new failure. The builder's 18 has 2 more: `test_parameters_contract` skips in the export (`docs/references/FreeCAD is not checked out`), and `test_uat_runner_container` passed here (Rosetta-dependent). |
| infc 26.3 | plan §3 command, workdir `/tmp/fcb-infc-v` | `Ran 1533 tests in 140.102s`, `FAILED (failures=32, errors=47, skipped=1)`, `exit=1 secs=141`. The 79 names equal the builder's `tests/uat/run/2026-12-09-s14-3-baseline263/failing-tests.txt` exactly (sorted diff empty after removing subTest suffixes). |
| e2e | `uv run python scripts/automation/run_mcp_e2e.py` | **24/29**. `query_capabilities freecad=26.3.0`. 5 FAIL = `query_screenshot` on every golden model, `RECOMPUTE_ERROR`; server stderr `AttributeError: module 'FreeCADGui' has no attribute 'subgraphFromObject'`. Same count and cause as the builder (owner 14.3b). |
| check_harness | `uv run python tests/close-loop/check_harness.py` | rc 0, 6 PASS / 0 FAIL, `freecad-elements: FreeCAD element_count=331 missing menu items=[]` |
| query_capabilities | MCP `freecad-buddy-docker` | `status OK`, `freecad_version "26.3.0"`, `element_map_available true`, `varset_backend "varset"` |
| VarSet bench | see Q6 | 26.3 n=4: 1.360, 0.782, 5.527, 5.570 s |

Logs (scratchpad, not committed): `pytest-head.txt`, `infc263.log`, `e2e.txt`, `check_harness.txt`, `check_harness-red.txt`, `q2-badsha-build.log` under `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy/17a462cc-72c5-440f-9cac-d4c59e34880c/scratchpad/logs/`.

## Falsification (break once, confirm red)

| Claim | Break | Result |
| --- | --- | --- |
| Q2 wrong digest fails the build | Exported Dockerfile, `FREECAD_SHA256=e202…` changed to `f202…`; `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker build --build-context addon=<empty dir> -t fcb-desktop:verify-badsha .` | rc 1. `sha256sum: /tmp/freecad.AppImage: FAILED`, `WARNING: 1 computed checksum did NOT match`, `ERROR: failed to build`. No `verify-badsha` image was created. `fcb-desktop:local d078e6f39797` unchanged. |
| R1-5 worker test catches the old guard | Export: `worker.py` replaced by the 557364f1 copy, then restored | Old guard: test FAILS (`NameError: name 'shim' is not defined`, `NameError: name 'confirm' is not defined`). New guard: `1 passed`. |
| Q4 harness can go red | `fcb-freecad stop`, run `check_harness.py`, `fcb-freecad start` | rc 1: `FAIL freecad-logging-rule`, `FAIL freecad-elements: RuntimeError: no on-screen window of FreeCAD`. After restart: healthz `freecad_pid 12314`, harness 6/0. |
| R1-3 swap guard lists exact names | Allow-list regex from `swap-qt-gui.sh` at 9a048181 against sample names | listed `vkMapMemory2` symbol: allowed; unlisted `vkCmdDrawFoo`: REJECTED; `_ZN7QWindow4showEv@@Qt_6`: REJECTED. |

## AC map

| Q | Verdict | Evidence |
| --- | --- | --- |
| Q1 | PASS (record) | `tests/uat/run/2026-12-09-s14-3-baseline114/infc.log` in 9a048181. Not re-runnable: the 1.1.4 image is gone. |
| Q2 | PASS | Dockerfile at 9a048181 pins `FreeCAD_26.3-Linux-x86_64.AppImage` + `sha256sum -c`; break-once red above; live image reports 26.3.0. |
| Q3 | PASS | `query_capabilities` → `freecad_version "26.3.0"`; TC-S143-01. |
| Q4 | PASS | `check_harness.py` 6/0 and red when FreeCAD is stopped; UAT screenshots below. |
| Q5 | **OPEN** | At 9a048181: R1-12 open (lexical sort of version folders; `v26-10` < `v26-3`), fixed on the branch after 9a048181 (§ Fix round). `git grep v1-1` outside `_bmad-output`, `docs/references`, `tests/uat/run`: only `tests/external/test_uat_watchdog.py:239` (deliberate older sibling) and Windows `%APPDATA%\FreeCAD\v1-1\` lines in 4 `.knowledge-base/technical/standards/testing/*.md` files. Those are standards, not history; the builder lists them for 14.3b because the Windows `v26-3` name is not measured. No `v1-1` in `src/`, `scripts/`, `tests/close-loop/`. No 1.1 compatibility path. |
| Q6 | PASS | Bench below. |
| Q7 | PASS | infc 1533 / 32 F / 47 E / 1 S, same 79 names as the builder baseline. |
| Q8 | PASS (e2e) | `run_mcp_e2e.py` 24/29, 5 failures one cause class (`subgraphFromObject` removed in 26.3, owner 14.3b). `run_mcp_edge_cases.py` not re-run by me (only one sweep asked). |
| Q9 | PASS | ruff, 5 scripts, pytest 16 failed ⊂ Appendix A. |
| Q10 | PASS | `git diff 557364f1 9a048181 -- CLAUDE.md AGENTS.md` empty. `CLAUDE.md:196` still says `FreeCAD 1.1.4`; listed for the user in `build-14-3.md`. Spine "Python 3.11" vs AppImage 3.13 reported, not edited. |
| Q11 | PASS for this Story | See below. |

### Q6 VarSet bench

Copy: `cp` of the reference to `tests/uat/run/2026-12-09-s14-3-verify/ref-copy.FCStd` (sha256 `1db4d535…0bac`, equal to the original); deleted after the run. Script `tests/uat/run/2026-12-09-s14-3-verify/bench_varset.py` = builder's script with only the two paths changed. Run: `docker exec -u cua fcb-desktop bash -c '... BENCH_TAG=fc263-verify FREECAD_USER_HOME=/tmp/bnv/home /opt/freecad/AppRun freecadcmd -u /tmp/bnv/u.cfg -s /tmp/bnv/s.cfg .../bench_varset.py'`. Result `result-fc263-verify.json`.

| Run | samples s | objects recomputed | mean | median |
| --- | --- | --- | --- | --- |
| builder 26.3 | 5.860, 0.856, 5.385, 5.479 | 35, 31, 35, 35 | 4.40 | 5.43 |
| verifier 26.3 | 1.360, 0.782, 5.527, 5.570 | 31, 31, 35, 35 | 3.31 | 3.44 |
| builder 1.1.4 | 47.385, 46.526, 47.355, 48.112 | 90 each | 47.34 | 47.37 |

Verifier 26.3 vs builder 1.1.4: mean 14.3x, median 13.8x, worst (slowest 26.3 vs fastest 1.1.4) 8.4x. The ≥ 5x line stands on the builder's 1.1.4 numbers; the 1.1.4 side cannot be re-measured (image gone). The 26.3 samples are bimodal: 31 objects ≈ 0.8–1.4 s, 35 objects ≈ 5.4–5.6 s. Same pattern as the builder. Cause not investigated. All values are amd64 under Rosetta.

### Q11

- `ps` on the host: no FreeCAD / `freecadcmd` process during or after the run.
- Original reference: mtime `2026-12-08T15:57:49` (before today), sha256 `1db4d5353aae0c1f495c9acc571313e6a4f758762ccd3ac34e7e42a806fc1bac` (equal to the builder's record), `git status` clean in its repo. atime `2026-12-09T15:40:43` = the builder's `cp`.
- Host profile `~/Library/Application Support/FreeCAD/v26-3/CrashReports/crash-1796804395-35885.fcrash`: a host `/Applications/FreeCAD.app/.../freecadcmd` crash at `2026-12-09 15:19:55 +07`. This is before base commit 557364f1 (15:34:33), so it is the planning-phase host run the plan says was discarded, not Story 14.3. No file under the host FreeCAD profile folders is newer than 15:30.

## UAT (smoke)

Cases: `tests/uat/run/2026-12-09-s14-3-verify/TC-S143-smoke.md` (GWT, hard breaks checked). Runner: fresh subagent (sonnet, low). Evidence: `tests/uat/run/2026-12-09-s14-3-uat-r1/` (`RESULTS.md`, 2 PNGs). Screenshots went to the uat-r1 folder, not the verify folder, so each run keeps its own evidence.

| Case | Verdict | Key values |
| --- | --- | --- |
| TC-S143-01 box shows in 26.3 tree and view | PASS | `freecad_version 26.3.0`; volume 8000, `is_valid true`; tree query `BracketBlank` 6 rows (2 items labelled `BracketBlank`); `verify_state` `satisfied`; `01-box-on-26.3.png` 273590 B |
| TC-S143-02 close empties the tree | PASS | before close `verify_state` `satisfied`; after close `document_list` 0, query `CloseProbe` 0 of 331; `verify_state` Start frame `satisfied`; `02-after-close.png` 250755 B |

Screenshots read by the verifier:
- `01-box-on-26.3.png`: Part Design workbench; tree `s143_bracket_blank` > `BracketBlank`; one grey box, 2:1 top face, fills the view (fit); tab `s143_bracket_blank : 1*`. Window title `FreeCAD 26.3.0` from `list_windows`.
- `02-after-close.png`: Model tree empty; only the `Start` tab; the "Welcome to FreeCAD" first-run panel. Matches a closed document.

## Findings

| Id | Q | Severity | Status | Note |
| --- | --- | --- | --- | --- |
| R1-12 | Q5 | medium | closed at 5f08692f | lexical version-folder sort; proof in § Fix round (M1, M2) |
| V-2 | Q5 | low | open at 7d1409e2 | `rpc_client._live_records` `except OverflowError` around `pid_alive` has no test (mutant C survives). Real on POSIX for pid 2^31..2^32-1; product code at head is correct. § Round 4. |
| V-1 | Q5 | low | deferred to 14.3b (leader) | Windows `%APPDATA%\FreeCAD\v1-1\` lines remain in 4 `.knowledge-base/technical/standards/testing/*.md` files (Windows `v26-3` name not measured). |

No product defect found beyond R1-12.

## Verdict at 9a048181

**FAIL (one open item)**: Q5 has R1-12 open. Every other row PASS. V-1 is 14.3b work (leader). The verdict turns to PASS when the fix-round head passes § Fix round.

## Fix round (final head 5f08692f)

Head `5f08692f4316596f9efbf29ab3921d1645cca451`. Commits since 9a048181: 6341a912, 24d2e552, 882125f2, 5f08692f. Code diff: `src/freecad_buddy/adapters/rpc_client.py` (`_appdata_dirs` returns every `v*` folder, numeric version sort; `_live_records` ranks records by file time across all folders), `scripts/automation/uat_watchdog.py` (`v*` glob, numeric sort), and their two host test files. No file under `tests/close-loop/` changed.

Host gates in a fresh export of 5f08692f (own `.venv`, not shared with the red team):

| Gate | Result |
| --- | --- |
| `uv run ruff check .` | rc 0 |
| 5 scripts checks | each rc 0 |
| `uv run pytest tests/external -q -p no:cacheprovider -rf` | **15 failed, 2115 passed, 6 skipped**: 13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper` (Appendix A). `test_rpc_client::…versioned_freecad_dir…` now passes (it was Appendix A, fixed by R1-12). The builder's 17/4 adds `test_parameters_contract` and `test_uat_runner_container`, which skip or pass in an export (see the 9a048181 row). No new failure. |

Mutants (script `mutants.py` in the scratchpad; each applied alone to the export, `tests/external/test_rpc_client.py` + `test_uat_watchdog.py` run, file restored; restored run 42 passed):

| Mutant | Result | Killed by |
| --- | --- | --- |
| M1 `_appdata_dirs` lexical sort (R1-12 old code) | 2 failed | `test_should_find_the_versioned_freecad_dir_when_no_appdata_variable_is_set[darwin]`, `[linux]` |
| M2 watchdog lexical sort | 1 failed | `test_should_find_the_newest_version_folder_when_the_workdir_variable_is_unset` |
| M3 watchdog glob `*` | 1 failed | same watchdog test (`backup-2026` outranks `v26-10`) |
| M4 `rpc_client.py` at 882125f2 | 1 failed | `test_Should_return_the_newest_file_across_folders_When_two_folders_hold_live_records` |
| M5 (verifier) `_live_records` sort `reverse=False` | 1 failed | same cross-folder test |
| M6 (verifier) `_appdata_dirs` returns `versioned[:1]` | 4 failed | both versioned-dir tests, `test_Should_find_the_live_record_in_an_older_folder_When_the_newest_one_holds_a_dead_record`, the cross-folder test |

Container: not re-run. The image still holds the 9a048181 `rpc_client.py`; the container has one version folder (`v26-3`), so the new ranking cannot change its behaviour, and no container-side file changed. infc, e2e, bench and UAT results above stand. The image picks up the new `rpc_client.py` at the next rebuild.

R1-12: closed with proof (M1, M2 red; head green).

## Verdict at 5f08692f

**PASS.** Q1–Q11 met for Story 14.3 scope. R1-12 closed. V-1 deferred to 14.3b by the leader. Open for 14.3b (not this Story): `query_screenshot` / `subgraphFromObject` (40 infc errors, 5 e2e fails), the other 39 infc failures, CI and pin moves, `CLAUDE.md:196` text.

## Round 4 (head 7d1409e2, code head d796c49f)

Commits since 5f08692f: 80cc5e5e (skip non-object records), bef21858 (skip bool pid; catch `RecursionError`; catch `OverflowError` from `pid_alive`), d796c49f (`process.pid_alive` returns `False` for `pid > 0xFFFFFFFF`), 7d1409e2 (docs). Code diff: `src/freecad_buddy/adapters/rpc_client.py`, `src/freecad_buddy/usecases/process.py`, and their tests. No container-side file changed; container not re-run (leader).

Host gates in a fresh export of 7d1409e2:

| Gate | Result |
| --- | --- |
| `uv run ruff check .` | rc 0 |
| 5 scripts checks | each rc 0 |
| `uv run pytest tests/external -q -p no:cacheprovider -rf` | **15 failed, 2123 passed, 6 skipped**: 13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper` (Appendix A). No new failure. Builder's 17 adds the two export-dependent tests named above. |

Mutants (script `mutants4.py` in the scratchpad; each applied alone; `tests/external/test_rpc_client.py` + `tests/external/test_process.py`; restored run 30 passed). Test name below = `test_Should_skip_a_malformed_newer_record_When_an_older_folder_holds_the_live_record[<id>]` unless stated.

| Mutant | Result | Killed by |
| --- | --- | --- |
| R red-team reproductions: `rpc_client.py` + `process.py` at 5f08692f | 6 failed | `[list]`, `[null]`, `[huge-pid]`, `[bool-pid]`, `[deeply-nested]`, `test_Should_report_dead_When_the_pid_does_not_fit_a_windows_process_id`. Green at head. |
| B remove `if not isinstance(record, dict): continue` | 2 failed | `[list]`, `[null]` |
| C remove `try/except OverflowError` around `pid_alive` | **survives** (30 passed) | none |
| D remove `or pid > _MAX_PROCESS_ID` | 1 failed | `test_Should_report_dead_When_the_pid_does_not_fit_a_windows_process_id` |
| E1 (verifier, bef21858) drop `or isinstance(pid, bool)` | 1 failed | `[bool-pid]` |
| E2 (verifier, bef21858) drop `RecursionError` from the `except` | 1 failed | `[deeply-nested]` |
| E3 (verifier, d796c49f) bound `>=` instead of `>` | survives | none. Info only: `0xFFFFFFFF` is a legal DWORD, and Windows pids are multiples of 4, so this edge has no real effect. |

Why C survives: the `huge-pid` case uses `2**64`, which the new DWORD bound in `process.py` rejects before `os.kill`. So no test reaches the `except OverflowError` in `rpc_client.py`. The guard still matters on POSIX: `os.kill` takes a C `int`. Measured on the macOS host: `os.kill(2**31 - 1, 0)` → `ProcessLookupError`; `2**31`, `2**32 - 1`, `2**32` → `OverflowError`. Probe (`probe_c.py`, a record `{"pid": 2147483648}`): mutant C → `discover raised OverflowError signed integer is greater than maximum`; head → `discover -> None`. Fix suggestion for the builder: add `'{"pid": 2147483648}'` to the `junk` parameters (kills C on POSIX).

## Verdict at 7d1409e2

**PASS.** Q1–Q11 met for Story 14.3 scope; product behaviour at head is correct for every probed malformed record. bef21858 and d796c49f are proven by mutants E1, E2, D, B. One low test gap: **V-2**, the `OverflowError` guard has no test (mutant C survives). The leader decides: fix now with one extra parameter, or accept. V-1 stays 14.3b. The 14.3b list under § Verdict at 5f08692f is unchanged.
