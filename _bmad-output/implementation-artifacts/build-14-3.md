# Build report: Story 14.3 (FreeCAD 26.3 container move)

Branch `feat/gui-responsiveness-14-3` from `feat/gui-responsiveness` @ 557364f1e033a97858e3b19e459f1a803d470ff8. Spec: `spec-14-3-move-to-freecad-26-3.md`. Quality bar: `quality-bar-14-3.md`.
Scope per decision 11: image, baselines, timing, `v1-1` paths, UAT smoke, e2e. NOT in this Story (14.3b): `ci.yml`, `canary.yml`, `addon/package.xml` pins and pin test, infc port to green, reference re-capture, full UAT suite, GitHub CI run.

## Measured facts about the 26.3 AppImage

`FreeCAD_26.3-Linux-x86_64.AppImage`, sha256 `e2028091b1e4168ce75f62f49e9a6694932f7865911a712efed1368ee96c39b2` (equal to the GitHub asset digest and to a local `shasum`). Run in a throwaway container:

| Item | 1.1.4 image | 26.3 image |
|------|-------------|------------|
| Qt | 6.8.3 | 6.11.3 (qtbase sha256 `46de0710b594945a5d446ae44354daa386141c6903c53781b2ca547bc62f8f8f`) |
| Python | 3.11 | 3.13.18 (conda-forge) |
| numpy | 1.26.4 | 2.5.3 |
| `getUserAppDataDir()` | `.../FreeCAD/v1-1/` | `.../FreeCAD/v26-3/` |
| Extracted tree | readable by all | not readable by `cua`; Dockerfile adds `chmod -R a+rX /opt/freecad` |

Spine AD-11 and `project-structure.md` §3 say "Python 3.11" for the 26.3 leg. The 26.3 AppImage runs Python 3.13. The CI leg (conda-forge, not the AppImage) can stay 3.11: `api.anaconda.org/package/conda-forge/freecad/files` lists linux-64 builds `freecad-26.3-py311h849bd99_0`, `py311h923a8a3_0`, `py312…`, `py313…`, `py314…` (2 each). Spine not edited. Evidence for 14.3b.

## Baselines (Q1, Q7)

Command (plan §3): `docker exec -u cua fcb-desktop bash -c 'cd /tmp/fcb-infc && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=... FREECAD_BUDDY_WORKDIR=... /opt/freecad/AppRun freecadcmd -u user.cfg -s system.cfg /repo/tests/run_tests.py'`. `/repo` is the story branch tree.

| Image | Ran | Failures | Errors | Skipped | Time |
|-------|-----|----------|--------|---------|------|
| 1.1.4 (`fcb-desktop:fc114`, id `8cb31e4be6fa`) | 1533 | 0 | 0 | 1 (`test_render_unavailable_reports_available_false_with_reason`) | 153 s |
| 26.3 (`fcb-desktop:local`, id `d078e6f39797`, final image; the same run on the first 26.3 image, log `infc-first-image.log`, gave the same 32/47/1) | 1533 | 32 | 47 | 1 | 131 s |

Logs: `tests/uat/run/2026-12-09-s14-3-baseline114/infc.log` (tail: `Ran 1533 tests in 153.353s`, `OK (skipped=1)`, `exit=0`, `secs=154`), `.../baseline263/infc.log` (tail: `Ran 1533 tests in 130.032s`, `FAILED (failures=32, errors=47, skipped=1)`, `exit=1`, `secs=131`), `.../baseline263/failing-tests.txt` (79 lines, `FAIL|ERROR module.Class.method`; two test methods appear twice because two classes share a name).
26.3 failures by module: `test_screenshot` 40 errors (all 40 end in `AttributeError: module 'FreeCADGui' has no attribute 'subgraphFromObject'`; `render_probe.py:303` calls it), `test_feature_parameters` 5, `test_document_undo` 5 (digest equal where the test expects a change, e.g. `'8c7c…947f' == '8c7c…947f'`), `test_tnp_guard` 3, `test_set_parameters_placement` 3, `test_script_exec_bracket` 5, `test_export_tools` 5 (3 3MF multi-object errors, 2 STEP schema restore), `test_mutation_protocol` 2, `test_feature_expressions` 2, one each in `verify_tools`, `sketch_tools` (2), `object_delete` (2), `g2_driver`, `feature_part`, `confirm_gate`, `assertion_primitives`. One error: `ReferenceError: Cannot access attribute 'Name' of deleted object`. No fix made (record only, owner 14.3b).

## Image build (Q2) and swap guard

- `Dockerfile`: 26.3 AppImage + SHA256, `QT_VERSION=6.11.3` + qtbase SHA256, `chmod -R a+rX /opt/freecad`. `tests/close-loop/README.md` text moved to 26.3 / Qt 6.11.3 / Python 3.13.
- First build stopped at `swap-qt-gui.sh`: the rebuilt `libQt6Gui` lacks 20 exports (19 `QVulkanDeviceFunctions::vk*` Vulkan 1.4 wrappers, Debian Bookworm has Vulkan headers 1.3; plus the 2 COLRv1 methods and `_init`/`_fini` already allowed; `libQt6XcbQpa` lacks `_init`/`_fini`). Measured: no `.so` in the AppImage imports any of them (positive control with a real imported symbol found 8 importers). Allow-list extended with the 19 Vulkan names and the measured COLRv1 name listed exactly (a wildcard version was tightened after review; regex checked: an unlisted `vk*` name and an unrelated symbol are both rejected). The "no importer" measurement covered every shared library and executable in the AppImage. No second Qt attempt was needed (the bounded-retry rule was not used).
- Break-once: `docker build --build-arg FREECAD_SHA256=0000…` → `/tmp/freecad.AppImage: FAILED`, `sha256sum: WARNING: 1 computed checksum did NOT match`, build error, no image.
- `requirements-site.txt` installed under Python 3.13 with `--require-hashes` unchanged (only the numpy comment changed: no numpy pin text).

## Q3, Q4: container on 26.3

- `query_capabilities` → `freecad_version: "26.3.0"`, `element_map_available: true`, `varset_backend: varset`.
- `uv run python tests/close-loop/check_harness.py` → 6 PASS / 0 FAIL (`freecad-elements: element_count=331 missing menu items=[]`).
- Journey: `document_create` → `feature_part_primitive` box 40x20x10 (`status OK`, volume 8000) → `view_fit_viewport` (fits, ratio 0.95) → `get_window_state` tree + `01-box-on-26.3.png` (read and judged: title "FreeCAD 26.3.0", tree `smoke_box`, 2:1 box filling the view) → `verify_state` `satisfied` ×2 → `document_close` → `verify_state` `unknown` (`observation_unavailable`) = red as designed, `02-red-after-close.png` shows an empty tree and the Welcome panel. Folder `tests/uat/run/2026-12-09-s14-3-smoke/`.

## Q5: `v1-1` → `v26-3`

Changed: `scripts/automation/{fcb_py.sh,run_mcp_e2e.py,uat_watchdog.py}`, `src/freecad_buddy/adapters/rpc_client.py` (comments only; the code scans `v*`), `tests/external/{test_fcb_py_wrapper,test_operator_settings,test_rpc_client,test_uat_runner_container,test_uat_watchdog}.py`, `tests/uat/{test-plan.md,APPENDIX-B-environment-setup.md,runner/README.md,probe/README.md,testcases/TC-18-tnp-support-follow.md}`, `README.md` (paths and "FreeCAD 26.3.x"). `test_uat_watchdog` keeps an older sibling folder `v1-1` beside `v26-3` to prove "newest wins". `git grep v1-1` outside history docs and outside `.knowledge-base` has no hit; the container paths in `.knowledge-base/technical/standards/testing/freecad-gui-e2e-harness.md:28` moved to `v26-3`. Windows host paths `%APPDATA%\FreeCAD\v1-1\` remain in `.knowledge-base/.../{freecad-gui-e2e-harness,freecad-automation-verification,freecad-native-validation,uat-run-practices}.md`, `tests/uat/probe/README.md`, `README.md`: the `v26-3` name was measured only on Linux (`getUserAppDataDir()`); the Windows and macOS forms are the same rule, not measured. Open for 14.3b. No 1.1 compatibility path added. Left for 14.3b (re-capture): values `1.1.x`/`1.1.4` in `tests/uat/**`, `benchmarks/**`, test fixtures; README Windows install folders `C:\Program Files\FreeCAD 1.1` (26.3 folder name unverified).

## Q6: VarSet timing (CAP-4)

Copy of the reference (source `3d-printer-ender2v2/.../sherpa-pico-sensor.FCStd`, sha256 `1db4d5353aae0c1f495c9acc571313e6a4f758762ccd3ac34e7e42a806fc1bac`; copy in `tests/uat/run/2026-12-09-s14-3-bench/`, not committed). Run as `docker exec -u cua fcb-desktop bash -c 'BENCH_TAG=<tag> FREECAD_USER_HOME=/tmp/bn/home /opt/freecad/AppRun freecadcmd -u u.cfg -s s.cfg /repo/tests/uat/run/2026-12-09-s14-3-bench/bench_varset.py'` (needs `freecadcmd`: under plain Python `import FreeCAD` deletes the script's module globals, see the worker fix). VarSet `sensor_parameters`, property `path_max_angle` (no expression reads it), set to 31, 32, 33, 34, `doc.recompute()` after each. Script `bench_varset.py`. Same container, same load. The `FineGrainedRecompute` value in the result files is `GetBool(key, True)`, so it is the default when the key is absent; it proves nothing about the preference.

| Image | recompute s (n=4) | mean | median | objects recomputed |
|-------|-------------------|------|--------|--------------------|
| 1.1.4 | 47.385, 46.526, 47.355, 48.112 | 47.34 | 47.37 | 90 each |
| 26.3 | 5.860, 0.856, 5.385, 5.479 | 4.40 | 5.43 | 35, 31, 35, 35 |

Both images run amd64 under Rosetta, so every absolute value is emulated and only the ratio is meaningful. The samples did not recompute the same object count on 26.3 (35, 31, 35, 35), so the ratio mixes unequal work; the 31-object sample is the 0.856 s one. Ratio mean 10.8x, median 8.7x, worst-case 26.3 sample vs best 1.1.4 sample 7.9x. Line is ≥ 5x: PASS. Absolute 26.3 values (0.9–5.9 s) are near the research 4–5 s; 1.1.4 (47 s) is slower than the research 32 s (Rosetta). The 0.856 s sample recomputed 31 objects; cause not investigated.

## Q8: e2e sweeps on 26.3

- First run failed at `initialize` (`McpError: Connection closed`). Cause (reproduced with `fcb-py -m freecad_buddy.hosts.headless.worker`): on 26.3 `import FreeCAD` deletes module-valued aliases from the `__main__` namespace (`shim`, `confirm`, `view_fit` vanished between two `sys.stderr` probes around `import FreeCAD`; a module imported as `os_alias` vanished too, `json`/`os` kept), so `run()` died with `NameError: name 'shim' is not defined` and the worker exited. Fix `src/freecad_buddy/hosts/headless/worker.py` `__main__` guard: `from freecad_buddy.hosts.headless.worker import run as run_in_module`. Not reproduced under `runpy.run_module` (private namespace).
- After the fix `run_mcp_e2e.py`: 24/29 checks pass. The 5 failures are `query_screenshot` (`RECOMPUTE_ERROR`, server log `AttributeError: module 'FreeCADGui' has no attribute 'subgraphFromObject'`), the same cause as the infc `test_screenshot` errors (owner 14.3b).
- `run_mcp_edge_cases.py`: 13/14. Failure `export_multi_object` returned `OK` where the script expects `INVALID_INPUT` for `objects: [obj, obj]`. `usecases/exports.py:204-217` (`_selected_shapes`) accepts several objects and has no duplicate check, so `[obj, obj]` exports two products on any FreeCAD version; the 1.1.4 infc `MultiObjectExportTest` passes. The script's expectation is stale (pre-existing, not a 26.3 effect); no 1.1.4 sweep was run. Both sweeps were re-run on the final image with the same counts (24/29, 13/14).

## Q9: host gates

`uv run ruff check .` clean; `check_imports`, `check_status_vocab`, `gen_schemas --check`, `check_provenance`, `check_skill_shape` OK; `uv run pytest tests/external -q`: 18 failed, 2108 passed, 4 skipped (same 18 as plan Appendix A: 13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`, `test_parameters_contract`, `test_rpc_client` versioned dir on macOS, `test_uat_runner_container` Rosetta).

## Q10: CLAUDE.md and spine

CLAUDE.md (identical copy `AGENTS.md`): line 196 `smoke test and native validation drives FreeCAD 1.1.4 inside the Linux container described in`. No "Python 3.11" or `v1-1` line. Spine/design: "Python 3.11" for the 26.3 leg (AD-11 Stack row, `project-structure.md` §3) vs AppImage Python 3.13; spine Deferred row says `<freecadmin>` is "1.1 today" (still true: 14.3b).

## Q11

No FreeCAD ran on the host. The original reference FCStd was only copied (`cp`) and hashed. `tests/close-loop/check_harness.py` and `docs/references/FreeCAD` were already modified in the working tree before this Story (user's Rosetta fix; leader's clone); Q4's 6/0 ran on that checker; this Story does not commit either. The copy under `tests/uat/run/2026-12-09-s14-3-bench/` was deleted before the commit.

## Review (round 1)

Lenses (no `name` allowed for a teammate, so identified by prompt): review-blind-hunter-r1-s14-3 (opus, high), review-edge-cases-hunter-r1-s14-3 (opus, high), review-verification-gap-r1-s14-3 (sonnet, medium). Triage rows: spec `## Review Triage Log`.

## Version-folder pick (Q5)

`rpc_client._appdata_dirs` lists every `v*` FreeCAD user-data folder that holds a `freecad-buddy/` folder, newest first by its numbers, and `rpc_client._live_records` ranks the live records of all of them by file time (newest first, per-file `stat` guard). A stale record in a newer folder cannot hide a live listener in an older one, and the newest file wins, as in the design. Tests (`tests/external/test_rpc_client.py`): `…live_record_in_an_older_folder…dead_record` (`discover()` returned `None` on the code before this change), `…newest_file_across_folders…` (failed on the folder-first walk), full-order and base-variable list tests. `uat_watchdog.default_workdir` takes the newest `v*` folder by its numbers (`v26-10` above `v26-3` above `v1-1`); the watchdog only looks at `v*` names (a sibling such as `backup-2026` is ignored). The two small key expressions are separate copies on purpose: the watchdog script is standalone and imports nothing from `freecad_buddy`. Tests: `test_uat_watchdog…newest_version_folder` (folders `v1-1`, `v26-3`, `v26-10`, `backup-2026`) and `test_rpc_client…versioned_freecad_dir_when_no_appdata_variable_is_set[darwin|linux]` (folders `v1-1`, `v26-3`, `v26-10`); each failed on the previous code and passes now. Host gates after the change: `ruff check .`, `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` clean; `pytest tests/external` 17 failed / 2115 passed / 4 skipped (17 of the 18 host failures; the macOS-path `test_rpc_client` one now passes because the test sets `sys.platform`). The running container image still holds the pre-fix copy of `rpc_client.py`; it has one folder (`v26-3`), so its behaviour does not change.

## Not verified / open

- Full UAT suite, CI run: 14.3b.
- The 0.856 s sample.
- `export_multi_object` on 1.1.4.
- Windows install-folder names for 26.3 in `README.md`.
- (Resolved after review: `tests/external/test_headless_worker_main.py` starts the worker with `-m` against a stub `FreeCAD.py` that applies the same cleanup; it fails on the old `__main__` guard and passes on the new one.)

## Round 4

Base 5f08692f. Head d796c49f. Commits: 80cc5e5e, bef21858, d796c49f.

- R4-1: `_live_records` skips a record that is not a JSON object, a bool pid, deeply nested JSON, and a pid that makes `pid_alive` raise. Tests: `test_Should_skip_a_malformed_newer_record_When_an_older_folder_holds_the_live_record` (list, null, huge-pid, bool-pid, deeply-nested). Red on 5f08692f: 3 of 3 failed at first; bool and nested cases red on 80cc5e5e. Green after. Cross-folder newest-file test and older-folder live-record test stay green.
- R4-2: tests for the stat guard and the glob guard. Mutant without the stat guard: 1 failed. Mutant without the glob guard: 1 failed. (The first stat test put the vanishing file in a second folder, so the glob guard hid the mutant; it moved into the live record's folder.)
- Windows: `pid_alive` returns False for a pid above 0xFFFFFFFF (`usecases/process.py`). New `tests/external/test_process.py`: red before, green after, runs on any host.
- Lenses (Blind opus, Edge opus, Verification sonnet): no high. Patched: bool pid, `RecursionError`, Windows pid range, unreachable `ValueError`. Not patched: FIFO or large file read (row 45), host/port check (row 46). Triage rows 40-47.
- Gates: ruff clean; 5 scripts checks pass; `pytest tests/external`: 17 failed, 2123 passed, 4 skipped. The 17 are Appendix A (13 cua wrapper, 2 py wrapper, parameters contract, uat runner container). `test_rpc_client` passes on this host. `ruff format --check` flags 3 old files I did not touch.
- Not verified: Windows run of `pid_alive`; container; CI.
