# Story 14.3b: red team

Scope: whole Story diff `3f57b741...4495be7b`, round-2 batch `da7b1f79...4495be7b` first. Method: `bmad-code-review` lenses run inline (adversarial, edge cases, verification gap). Work tree: `git archive 4495be7b` export in the scratchpad (removed after the run). Host only: pytest with the repo uv env, fakes, `gh api` and the anaconda API (read only). No FreeCAD on the host, no container, no Docker, no cua tools.

Not re-reported: round 1 and round 2 triage in `build-14-3b.md`, ledger rows in `review-ledger-14-3b.md`, decision 17 (own scene headless), decision 18 (bridge touches a person's GUI edit).

## Reproduced

| RT | Severity | Q | File:line | Finding |
| --- | --- | --- | --- | --- |
| RT-1 | medium | Q1 | `src/freecad_buddy/usecases/verify.py:470` | The purge guard's geometry compare has no test. Delete the line and every test stays green. |
| RT-2 | medium | Q3 | `tests/infc/test_mutation_protocol.py:319`, `:197`, `:325` | Under `abort_proof_mismatch` the abort really restores. 3 "snapshot restore" tests pass with a no-op restore. |
| RT-3 | low | Q8 | `scripts/automation/uat_watchdog.py:168`, `run_mcp_e2e.py:63-64`, `fcb_py.sh:26` | Empty `fcb-freecad userdir` output is not refused. All 3 callers continue with a wrong path. |
| RT-4 | low | Q1 | `src/freecad_buddy/usecases/verify.py:428-439` | Bbox signature misses a line that flips to the other diagonal. Not the same case as the accepted "swapped endpoints". |
| RT-5 | low | Q7 | `benchmarks/g3/fault-injection/score_g3_replay.py:363` | `comparable_frame` hides a change of owner object when origin, axes and `#<id>` stay equal. |
| RT-6 | low | Q4 | `src/freecad_buddy/adapters/render_probe.py:272-273` | No automated test renders in `gui_constructed` mode. A mutant that always uses the own scene passes. |

### RT-1: purge guard compare untested (medium, Q1)

`read_sketch` purges `Touched` only when `_geometry_signature(obj) == signature_before` (`verify.py:470`). The round-2 test `test_should_change_the_geometry_signature_only_when_the_geometry_changes` (`tests/infc/test_verify_tools.py:876`) tests `_geometry_signature` alone. It changes the geometry count with `addGeometry`. No test makes `solve()` move geometry and then asserts that `Touched` stays. The ledger row "V-B3 signature guard untested -> new test, m10 red" is therefore only half true: m10 broke the function, not the guard.

Reproduction: host fake sketch whose `solve()` moves a line and sets `Touched`. The product code is right. The mutant that deletes line 470 purges.

```
$ PYTHONPATH=<export>/src uv run python repro/rt_purge_guard.py
verify from <export>/src/freecad_buddy/usecases/verify.py
solve moves line (0,0)-(10,10) -> (0,0)-(20,20)            purged=False State=['Touched']
solve flips line to anti-diagonal (0,10)-(10,0)            purged=True State=[]
MUTANT (no signature compare): solve moves line            purged=True State=[]
```

The suite cannot see the mutant. `grep -n "Touched\|purge\|_geometry_signature" tests/infc/*.py` shows only `test_verify_tools.py:874` (the unchanged-geometry case) and `:876-885` (the function test).

Fix: one infc test. Open a file sketch whose stored geometry does not satisfy its constraints (write a moved `Geometry` with `purgeTouched`, then save and reopen), call `verify_sketch`, then assert `"Touched" in sketch.State`.

### RT-2: plant tests pass with a no-op snapshot restore (medium, Q3)

`abort_proof_mismatch` (`tests/infc/rollback_plant.py:57-77`) forces the first compare to fail. The abort still restores on 26.3. The snapshot restore then replaces a document that is already correct. So a restore that does nothing gives the same result for 3 tests:

- `test_snapshot_restore_preserves_the_document_label` (`:319`): a no-op restore keeps the label by definition. This test cannot go red for a restore defect.
- `test_hash_mismatch_escalates_to_the_snapshot_restore_and_reports_the_path` (`:197`): `assertNotIn("Sph6031", ...)` and `fingerprints_equal(...)` are true because of the abort, not the restore.
- `test_rollback_deletes_the_snapshot_on_both_proof_paths` (`:325`).

Reproduction: the builder's own mutant log for m2 (snapshot restore no-op).

```
$ grep -E "test_hash_mismatch_escalates|test_snapshot_restore_preserves_the_document_label|test_rollback_deletes_the_snapshot_on_both|test_a_snapshot_restore_of_a_body" tests/uat/run/2026-12-09-s14-3b-infc/mut_m2-snapshot-restore-noop.log
test_a_snapshot_restore_of_a_body_document_is_proven_on_mass_properties  ... FAIL
test_hash_mismatch_escalates_to_the_snapshot_restore_and_reports_the_path  ... ok
test_rollback_deletes_the_snapshot_on_both_proof_paths  ... ok
test_snapshot_restore_preserves_the_document_label  ... ok
```

The suite still kills m2: 6 other tests fail (`abort_restores_nothing` users and the body test). So no product risk today. The risk is a later edit that removes those 6 and keeps these 3. Fix: in these tests also assert `document is not original` (the restore reopens a new document), or run them under `abort_restores_nothing`.

### RT-3: empty `userdir` output accepted (low, Q8)

`fcb-freecad userdir` is `AppRun freecadcmd -c ... | sed | sed` under `pipefail` (`tests/close-loop/docker/bin/fcb-freecad:45-48`). A failing `freecadcmd` gives a non-zero exit, and all callers stop (good). A run that prints no `USERDIR=` line exits 0 with empty output. No caller checks for that.

```
$ uv run pytest -q -s repro/test_rt_14_3b.py
workdir: PosixPath('freecad-buddy/workdir') absolute: False
temp freecad-buddy/workdir/tmp: 0 snapshot dir(s) total, 0 render file(s)
rc 0 ['exec', '-i', '-u', 'cua', '-e', 'PYTHONPATH=/Mod/FreeCADBuddy', 'fcb-desktop', 'fcb-py']
4 passed
```

- `uat_watchdog.default_workdir()` returns the relative `freecad-buddy/workdir`. `check_temp` then reports "0 snapshot dir(s)" for a folder that is not the bridge's: a clean verdict without a measurement. It is reached only when no `~/.local/share/FreeCAD/v*/freecad-buddy/workdir` exists, so impact is small.
- `run_mcp_e2e.container_addon()` returns `/Mod/FreeCADBuddy`. `fcb_py.sh` passes `PYTHONPATH=/Mod/FreeCADBuddy` and runs. Both fail later with an import error that names the wrong cause.

Fix: refuse an empty answer (`test -n` in `fcb_py.sh`; `if not answer: raise` in the two Python callers).

### RT-4: bbox signature misses a diagonal flip (low, Q1)

Same reproduction as RT-1, second line: a line from (0,0)-(10,10) solved to (0,10)-(10,0) has the same bbox, so the product purges `Touched`. The dependent pad is then not recomputed. Build report accepts "swapped endpoints / arc direction". This is a different line, not the same point set. Only reachable when a file sketch's stored geometry differs from its solve, so low.

### RT-5: owner-tag change is not a frame drift (low, Q7)

`_ENTITY_HASH = re.compile(r":H-?[0-9a-f]+")` removes the `;:H<tag>` postfix. That tag is the owning object (`App/ElementNamingUtils.h:67`, `App/ElementMap.cpp:680-692`). Two faces that differ only in their owner compare equal:

```
#32:1;:H,F #32:1;:H,F      (from #32:1;:H366,F and #32:1;:H367,F)
compare_frames(...) == []  (also for the negative tag #32:1;:H-5,F)
```

The origin, axes and `#<id>` are still compared, so a hidden change needs equal geometry. Accepted design trade. Recorded so the next reader knows the limit.

### RT-6: GUI render path has no automated test (low, Q4)

Mutant: `if mode == "gui_constructed":` changed to `if False:` in `render_probe.py:272`, so GUI mode also draws the own scene (no per-object colour, no points).

```
$ PYTHONPATH=<mutant>/src uv run pytest -q tests/external -k render
87 passed, 2064 deselected
$ grep -rn "gui_constructed\|subgraphFromObject" tests/infc tests/external
tests/infc/test_screenshot.py:999 (docstring)
tests/external/test_render_probe.py:527, :543 (_LiveState only)
```

Every infc leg is headless (`FreeCAD.GuiUp` False), so on 1.1 the headless tests exercised `subgraphFromObject`; on 26.3 nothing does. Only UAT (TC-06) covers GUI-mode screenshots now. Decision 17 accepted the split; this records the coverage it lost.

## Not reproduced

All low (the rule). Each names the check that would prove or clear it.

| # | Q | File:line | Claim | Check to run |
| --- | --- | --- | --- | --- |
| N1 | Q3 | `tests/infc/test_feature_tools.py:2289-2334` | Likely medium if confirmed. `test_a_fillet_that_cannot_build_with_undo_off_is_restored_from_the_snapshot` was not ported. Its plant is `document.UndoMode = 0`, a no-op on 26.3 (`DocumentPyImp.cpp:975-983`, decision 16). The abort now removes the Fillet itself, so the test no longer covers the TC-05-08 case (abort restores nothing, false proven rollback). Its docstring says "the abort restores nothing". The m2 log did not run `test_feature_tools` (`grep -c test_feature_tools mut_m2-*.log` = 0). | Verifier, in the container: apply m2 (`_restore_from_snapshot` returns `document`), run `run_modules.py infc.test_feature_tools.DressUpTipTest.test_a_fillet_that_cannot_build_with_undo_off_is_restored_from_the_snapshot`. Green = false pass; port it to `abort_restores_nothing`. |
| N2 | Q1 | `tests/infc/test_mutation_protocol.py:772-775` | `test_enable_undo_reports_the_state_the_document_actually_holds` cannot go red on 26.3: the `UndoMode = 0` write is ignored, so a mutant `return True` in `shim.enable_undo` passes. | Container: mutant `enable_undo` returns `True`, run `infc.test_mutation_protocol.UndoProbeTest`. |
| N3 | Q4 | `src/freecad_buddy/adapters/render_probe.py:191-203` | `test_iso_tone_is_pinned` depends on the profile: `_configured_shape_color` reads `View/DefaultShapeColor`. A 26.3 GUI first-run that writes that key into the shared `cua` profile moves the pinned tone. Flaky, not a false pass. | Container: `grep DefaultShapeColor ~/.local/share/FreeCAD/v26-3/user.cfg` after a GUI start, then run `CameraToneTest`. |
| N4 | Q8 | `tests/close-loop/docker/bin/fcb-freecad:45-48` | Each `fcb-py` call now starts a second `freecadcmd`. At exit it saves `user.cfg` without condition (`App/Application.cpp:2026-2031`). This can overwrite the running GUI's newer preferences. | Container: set a preference in the GUI, run `fcb-py -c pass` while the GUI runs, compare `user.cfg`. |
| N5 | Q4 | `src/freecad_buddy/adapters/render_probe.py:359-391` | Pre-existing, not this Story: the scene draws a feature's own `Shape`. A Body's Tip and objects in an `App::Part` are in local coordinates, but focus framing uses the global `Body.Shape`. A moved Body can render off frame. Same in 1.1 `subgraphFromObject`. | Container: Body with `Placement` x=100, `query_screenshot` with a face focus, look at the image. |

## Cleared

- Round-2 Name compare in `shim.open_transactions_on_other_documents` (`shim.py:445`): real documents keep one Python object per document, so `is` and `Name` agree; the wrappers forward `Name`. No defect.
- Round-2 fail-closed guard (`verify.py:469`): a `None` signature now never purges. Correct.
- Round-2 plant `finally` (`rollback_plant.py:44-52`): the body's exception still propagates; only the rebind error is dropped. Correct.
- Canary: newest weekly is `weekly-2026.12.09`, asset `FreeCAD_weekly-2026.12.09-Linux-x86_64.AppImage` matches `*-Linux-x86_64.AppImage` (`gh api`). `permissions: contents: read`, xvfb as in the ci.yml render leg. conda-forge has `freecad 26.3` for `cp311` on linux-64 (anaconda API), so both pinned legs can resolve.
- Pin test (`tests/external/test_freecad_pins.py`): a float `26.3`, a second matrix entry, a literal spec, or a missing top-level `freecadmin` each go red.
- Mesh placement in the own scene: `Mesh.Topology` applies the placement (`Mesh/App/Mesh.cpp:322-327, 355-361`). Exactly one light: no node from `_shape_subgraph` adds one.
- `abort_proof_mismatch` patches only `_prove_rollback`'s first compare; the snapshot proof compare is real. No path where the plant proves a wrong document.
- Undo-disabled rollback branch still covered (`test_mutation_protocol.py:242-264`).
- Host gates on the export: `ruff check` clean; `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` exit 0; changed host test files 473 passed, 2 failed = the 2 known `test_fcb_py_wrapper` Appendix A failures.

## Verdict

**PASS.** No high finding. No product defect reproduced. RT-1 and RT-2 are medium test gaps: the code is right today, but some tests could not catch a regression. Patch both: they need about 3 test edits and no product change. The verifier must run N1 before close. If N1 is green under m2, it becomes medium and needs the same `abort_restores_nothing` port.
