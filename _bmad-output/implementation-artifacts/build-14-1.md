# Build 14.1: binary BRep rollback snapshot

Branch `feat/gui-responsiveness-14-1` from 3e2142b0. Spec `spec-14-1-binary-brep-snapshot.md`. Quality bar `quality-bar-14-1.md`.

## Change
- `usecases/shim.py`: `snapshot_save_settings()` sets `SaveBinaryBrep=true` and `CompressionLevel=SNAPSHOT_COMPRESSION_LEVEL` (1) in `User parameter:BaseApp/Preferences/Document`. It restores each key on its own in a `finally`, and removes a key that was absent. The constant carries its mechanism and measurement.
- `usecases/transaction.py` `_bracket`: only the snapshot `saveCopy` runs inside it. `document_save` is untouched.
- `scripts/automation/time_snapshot_phase.py`: reusable bench (phases `sketch_create` through the tool path = `run_mutation`, and `savecopy_operator`; JSON with n, mean, median, min, max, samples, commit, image id; `FCB_SNAPSHOT_LEVEL` override). 14.2 and 14.10 reuse it.
- `benchmarks/_registry/validators.yaml`: `run_mutation` `validator_sha` refreshed (393e415d -> 1f2f8145) because `transaction.py` changed (`test_gate_g2_exit` leg-b). `last_run` is unchanged: that validator has no driveable planted case (scorer `--check` in the container: 2 controls clean, 0 planted).

## Baseline and after (Q1, Q7)
Path: headless `freecadcmd` in `fcb-desktop` (FreeCAD 26.3, amd64 under Rosetta), repo `src` via `sys.path`, copy of `sherpa-pico-sensor.FCStd` (123 objects), `sketch_create` through the tool path, n=5 warm + 1 cold excluded. Files: `tests/uat/run/2026-12-09-s14-1-baseline/baseline.json`, `.../after/after.json` (committed). The copy is untracked.

| Phase | Baseline (3e2142b0, image 5e60aeba) | After (3636df51, image 2f07b51b) | Ratio |
|---|---|---|---|
| snapshot `saveCopy` mean / median | 11.72 / 11.57 s (11.48-12.34) | 1.95 / 1.97 s (1.89-2.00) | 6.0x |
| `sketch_create` mean / median | 29.42 / 28.86 s (28.0-31.3) | 17.33 / 17.38 s (17.0-17.7) | 1.70x |
| operator `saveCopy` (control, unchanged path) mean | 12.29 s, 52708497 B | 10.61 s, 52708497 B | same bytes |

An earlier after run on the working tree (same code, busier host) gave snapshot 2.76 s and `sketch_create` 21.87 s (1.35x). Rosetta timing moves by about 20% between runs; the baseline run is the only one before the change. SPEC CAP-1 (-50% `sketch_create`) is not met by 14.1 alone; the remaining ~15 s is fingerprint and recompute (14.2). Mean cold first call: 48.1 s baseline, 49.0 s after (cold call is dominated by the first fingerprint).
Level choice (n=3, `.../levels/*.json`): level 0 1.8/1.9/3.2 s, 1 2.4/2.4/2.2, 3 2.3/2.3/2.3, 6 3.0/3.8/3.8. Equal within noise for 0, 1, 3; 1 chosen (matches AD-5 research). File size per level not measured.

## Tests
- External `tests/external/test_snapshot_save_settings.py`: 6 pass (absent -> removed, set -> restored, one key set, restore on exception, per-key restore).
- infc `SnapshotSaveSettingsTest` (7 tests): spy sees (True, 1) inside `saveCopy` and the written snapshot has `.bin` entries and no `.brp`; operator values restored after commit; keys removed when absent; restored when `saveCopy` raises; forced rollback (`abort_proof_mismatch`) `rolled_back_via_snapshot` proven; Body+Pad forced rollback restores the Pad volume; `document_save` after a mutation keeps operator values and writes `.brp` entries equal to a control `saveCopy`. The tests save and put back the operator's profile keys.
- Mutants (log `infc/mutants.log`): no-op helper -> 2 fail (spy, raising saveCopy); helper that never restores -> 5 fail; none -> 0.
- Full infc in the container: 1565 OK (skipped 1), baseline 1558 + 7 new. Log `infc/infc3.log`.

## Gates
`ruff check .` clean; `check_imports`, `check_status_vocab`, `check_provenance`, `gen_schemas --check` OK; `check_skill_shape` exit 0; `pytest tests/external` 17 failed / 2139 passed / 4 skipped, the 17 are Appendix A (13 cua wrapper, 2 py wrapper, parameters_contract, uat_runner_container).

## UAT smoke (Q9) on the rebuilt image
Image 2f07b51b, FreeCAD 26.3, started with `fcb-freecad start`, healthz pid 574. `freecad-buddy-docker`: `document_create`, `feature_part_primitive` box, `sketch_create` (snapshot path), `document_save` to `/repo/tests/uat/run/2026-12-09-s14-1-after/smoke.FCStd`, `view_fit_viewport`. All `OK`, `post_verify.passed` true. A read-only `script_exec` showed the GUI's Document group has no `SaveBinaryBrep` and no `CompressionLevel` key after the mutations. The saved file holds `smoke_box.Shape.brp` (ASCII, operator format) and no `.bin`. `cua-driver-docker` `verify_state` on the FreeCAD window: `satisfied` (tree rows `smoke_box`, `smoke_sketch`). Screenshot `after/smoke.png` inspected: box in the 3D view, tree shows both objects. Document closed; FreeCAD left running with no open document. A GUI-visible snapshot rollback was not driven (needs a planted failure); that path is covered by infc.

## Finding: BinTools message (reported, not fixed)
Reopening a binary snapshot of a document with a `PartDesign::Pad` prints one `BinTools_ShapeSet::Read: File was not written with this version of the topology` per Pad. Cause: `Pad.SuppressedShape.bin` is a 0-byte entry (the ASCII `.brp` twin is also 0 bytes but reads silently). Evidence `infc/binprobe2.log`: ASCII open 0 messages, binary open 1; volumes of all objects equal after open. The full infc log shows 16 such lines (restore tests with Pads); the 3b baseline log has 0. Harmless in tests; in production the message appears only on a snapshot restore.

## Review (round 1)
Lenses: Blind Hunter (opus, high), Edge Cases Hunter (opus, high), Verification Gap Finder (sonnet, medium). Patched: comment placement in `shim.py`, per-key restore, tests above the `__main__` guard, profile put-back in tests, snapshot `.bin` read-back, raising `saveCopy` and Pad rollback tests, mutant log, bench N>=1 and snapshot-count check, bench docstring, after run at a commit, level data committed.
Not patched, decisions for the leader:
1. `usecases/preview.py:472` `live.saveCopy(path)` (preview TempDoc) still writes ASCII level 7. Not in AD-5/§1.2.1 scope; a preview on the reference document pays ~11.7 s. Suggest a follow-up story or an AD-5 clause.
2. GUI snapshot also renders a thumbnail (`SaveThumbnail`, `Gui/Document.cpp:1958`); FreeCAD's own recovery writer turns it off. All timings are headless, so the GUI snapshot cost is unmeasured.
3. A mutation that runs while Edit > Preferences is open (modal) can leak `CompressionLevel=1` into `user.cfg` through the Document page widget when the key was absent. Rare; accepted.
4. Restore (read) cost of the binary snapshot not timed.
5. `validators.yaml` `run_mutation.last_run` not re-scored (no driveable planted case).
6. The `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd` (52 MB) is untracked and not git-ignored; stage by name only.

## Fix round (leader items 1-4)
Commits a77a28d2 (thumbnail), 5629ec40 (preview), eac80fb1 (bench restore phase, `.gitignore`). Product change: `shim.py` +35/-32, `preview.py` +2/-1, so no new lens round.
1. `preview_dry_run` writes its TempDoc copy inside `snapshot_save_settings()`. infc `PreviewCopySettingsTest`: inside `saveCopy` the settings are (binary true, level 1, thumbnail false), operator values (false, 9, true) restored after, diff counts unchanged. Red: with the helper no-op'd the test fails (`infc/mutants_preview.log`); green otherwise.
2. `snapshot_save_settings` also sets `SaveThumbnail=false` and restores it like the other keys (each key through an `ExitStack` callback, so a failing step still undoes the keys already set). External fake-store tests (7 pass) and the infc read-back (spy sees `(True, 1, False)`). GUI cost of the thumbnail: measured in UAT (the verifier times a GUI mutation); not measured here.
3. Snapshot restore (`FreeCAD.openDocument` of the snapshot) on the copy, n=3, `restore/restore.json`: stock ASCII level 7 mean 2.77 s (2.92/2.72/2.67), binary level 1 mean 1.68 s (1.79/1.55/1.70). File 52.7 MB -> 43.7 MB. Restore is faster, not slower.
4. `tests/uat/run/2026-12-09-s14-1-baseline/.gitignore` holds `*.FCStd`.
Gates: ruff clean; infc container 1566 OK (infc4.log); external helper 7 pass. Smoke on rebuilt image a27ce220 (FreeCAD pid 394): box, sketch, `document_save`, `preview_dry_run` all OK; Document keys absent afterwards; saved file keeps `thumbnails/Thumbnail.png` and `.brp` (operator settings); `verify_state` satisfied; `after/smoke2.png` inspected. Document closed.

## Unstaged formatter changes (user to revert)
My mistake: `ruff format tests src` ran over the whole tree and reformatted files I do not own. They are unstaged (` M`), uncommitted, and parsed AST-equal to HEAD (formatting only, no logic change; checked with `ast.dump` per file). Revert with `git checkout -- <file>`:
src/freecad_buddy/contracts/fingerprint.py, src/freecad_buddy/hosts/gui_addon/bootstrap.py, src/freecad_buddy/usecases/sketches.py, tests/external/{test_check_imports,test_contracts,test_feature_contract,test_g2_benchmark,test_gate_g2_exit,test_harness_g0,test_harness_g1,test_managed_venv,test_scaffold,test_sketch_contract,test_version_consistency,test_view_fit,test_viewport_port}.py, tests/infc/{test_bootstrap_settings,test_confirm_gate,test_g2_driver,test_golden_models,test_screenshot,test_sketch_tools,test_tnp_guard}.py. (`tests/close-loop/check_harness.py` and the `_bmad-output` records were already modified before my work; not mine.)

## Round 3 (low batch R3-1..R3-4)
Base 22030256. Commits ff44ac8a (R3-1, R3-2, R3-3), 3662d063 (R3-4, own commit).

| Row | Fix | Red on 22030256 | Green after |
|---|---|---|---|
| R3-1 | `shim.snapshot_save_settings`: every undo runs best-effort (`_undo_all`); a restore failure is re-raised only when the block did not raise | `test_Should_propagate_the_block_error_When_a_restore_also_raises` fails: `OverflowError: signed integer is greater than maximum` replaces `OSError: disk full` (export of 22030256 + new tests) | 9 pass in `test_snapshot_save_settings.py`, incl. a second test: other keys restored, restore error raised when only the restore fails |
| R3-2 | `shim.py` comment: "level 6 is slower"; only levels 0/1/3/6 measured, binary BRep; `commit` in `levels/level-*.json` is `3e2142b0...+worktree` | n/a (comment, data) | JSON parses; `ruff check` clean |
| R3-3 | infc `SnapshotSaveSettingsTest`: thumbnail set by operator is False inside `saveCopy` and True after; absent key is absent after; setUp/cleanup now put back `SaveThumbnail` | Mutant (drop the thumbnail key from the helper) fails 4 infc tests, among them both new ones | container run `infc.test_mutation_protocol` + `infc.test_preview`: 137 OK (private path `/tmp/fcb-infc-141r3`, removed after) |
| R3-4 | `transaction.summarize_mutation`: no `(None)` clause; "snapshot path unknown" when the path is missing | `test_summarize_mutation.py`: 2 of 4 fail (`... proven: None.`) | 4 pass |

Side effect: `transaction.py` is a source of the `run_mutation` validator, so `benchmarks/_registry/validators.yaml` `run_mutation.validator_sha` is refreshed to `fa551c1c...` (same step as bc460d1b); `last_run` not re-scored.
Note: a first mutant run showed 0 failures because the container still served a stale `.pyc`; re-run with `PYTHONDONTWRITEBYTECODE=1` and a short wait gave the 4 failures above.

Gates: `ruff check` + `ruff format --check` clean on the 5 files I edited; `check_imports`, `check_skill_shape`, `check_status_vocab`, `check_provenance`, `gen_schemas` exit 0. `pytest tests/external` in an export of head + my files: 2146 pass, 15 fail, all known host failures (13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`; Appendix A). `test_gate_g2_exit` leg-b passes in the export. Not run: GUI, image rebuild (not needed: shim/transaction load from `/repo/src`).
