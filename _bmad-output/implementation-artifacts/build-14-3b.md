# Build report: Story 14.3b (infc port, references and pins on FreeCAD 26.3)

Branch `feat/gui-responsiveness-14-3b` from `feat/gui-responsiveness` @ 3f57b741. Spec `spec-14-3b-infc-port-and-pins-on-26-3.md`. Quality bar `quality-bar-14-3b.md`. Commits: 3e2edf08 (leader WIP of the first session), 4b8761dc (non-render port), 2aaee610 (render option C, re-capture, new tests), plus the review patch commit at the end.
Run folders: `tests/uat/run/2026-12-09-s14-3b-infc/` (infc logs, probes), `…-s14-3b-recapture/` (scorers, sweeps, compose), `…-s14-3b-smoke/` (images).

## Result

| Q | Result |
|---|--------|
| Q1 infc on 26.3 | `run_tests.py` in the container on the image-matching tree: **1538 run, OK (skipped 1), exit 0** (`full3.log`); three new classes (64 + 2 tests) pass after it |
| Q2 no loosened assertion | per-test table below; every changed expectation cites a FreeCAD source line or a container probe |
| Q3 plants | `abort_proof_mismatch` kept; new `abort_restores_nothing`; mutants below all red |
| Q4 render headless | own scene, no GUI app; test_screenshot 64 OK; render cost below |
| Q5 sweeps | `run_mcp_e2e.py` 29/29, `run_mcp_edge_cases.py` 14/14 on the image rebuilt from the story head |
| Q6 pins | ci.yml both legs `26.3`, canary weekly AppImage, package.xml `26.3`, `tests/external/test_freecad_pins.py` red on a wrong pin (break-once done for ci headless, ci render, package.xml) |
| Q7 re-capture | table below; 4 `entity` strings changed (naming hash), no geometry value changed |
| Q8 row 13 | `fcb_py.sh`, `run_mcp_e2e.container_addon()`, `uat_watchdog.default_workdir`, runner README use `fcb-freecad userdir`; deferred entry removed; the 4 `.knowledge-base` docs say `v26-3` |
| Q9 host gates | ruff clean; `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` OK; `pytest tests/external` 17 failed / 2127 passed / 4 skipped; the 17 are Appendix A exactly (13 `test_fcb_cua_wrapper`, 2 `test_fcb_py_wrapper`, `test_parameters_contract`, `test_uat_runner_container` Rosetta) |
| Q10 full UAT | not mine (verifier + UAT Runner). Smoke only: `check_harness.py` 6/0; box on 26.3 viewed (`…-s14-3b-smoke/01-box-on-26.3.png`: title "FreeCAD 26.3.0", tree `smoke_box`, 2:1:0.5 box, edges drawn); `verify_state` `satisfied`; GUI `query_screenshot` OK |
| Q11 CI | not run (no push). Canary shell and conda 26.3 legs are UNVERIFIED until the leader's push |
| Q12 | FreeCAD never ran on the host; the reference FCStd was not opened |

## Findings (26.3 behaviour, with evidence)

1. **`FreeCADGui.subgraphFromObject` is gone in a console process** (40 `test_screenshot` errors, 5 e2e). `Main/FreeCADGuiPy.cpp:70-76` gives the console import only `BootstrapMethods`; the full surface exists after `Gui::Application(true)` (`Gui/Application.cpp:516-590`).
2. **GUI app alive + non-main thread = blocked property write.** After `FreeCADGui.showMainWindow()` the hooks `qtIsMainThread` / `qtInvokeOnMain` (`Gui/Application.cpp:413-432`, `App/Application.cpp:838-843`) make a property write or recompute from another thread a blocking Qt call. Probe `probe_thread.py`: without the GUI app the write takes 0.000 s; with it the thread is still blocked after 3 s and after `processEvents()`. Chain to the crash: the intermittent SIGSEGV/bus error of the full suite (`full1.log`, `full2.log`) was a leaked thread of `test_script_exec_bracket` (`TimeoutTest`, `ListenerTest`) blocked in a FreeCAD call while the main thread worked on. **Product finding for AD-4/AD-27, no change made:** `tool_catalog.py:2187-2210` runs the headless worker's `script_exec` body on `Marshal(ThreadExecutor())`; with a live GUI app in that process the body would block and the call would time out. Option C keeps the worker free of a GUI app, so it does not occur today. Any future change that builds `Gui::Application` in the worker needs a decision on this.
3. **Teardown crash after `showMainWindow`**: an empty script that only calls it exits 139 (control exits 0). Upstream-class finding (FreeCAD 26.3, container). Not reachable now.
4. **`Document.UndoMode` always reads 1, writes are ignored** (`DocumentPyImp.cpp:975-983`).
5. **Transactions are booked lazily** (`Document.cpp:290-293, 455-482`): an empty transaction records no step; `Document::undo` drops the booked one (`:204`); `Document.openTransaction` no longer opens an application transaction (probe `probe_undo2.py`, `probe_undo3.py`).
6. **A bare `removeObject` leaves an automatic `Delete` transaction open** (`HasPendingTransaction` True) and the next bracket joins it (`probe_remove.py`, `probe_common2.py`). Product risk, **not fixed**: deferred-work entry written (blocker: AD-5 decision commit / refuse / isolate).
7. **Multi-byte UTF-8 corruption in saved XML.** A multi-byte character that straddles a byte offset near 44.5 KB (and 93.6 KB) of the saved document reads back as `?` (`probe_string.py`: `"a" * p + U+3CD8 * 40000`, p = 1, 2, 4, 5 corrupt; p = 0, 3 fine; a 1,111,937-code-point string corrupts at index 15515). Upstream-class finding for an issue. Product exposure checked by `MultiByteOffsetRollbackTest`: when the snapshot reopens the string changed, the rollback reports `rolled_back: False`; it never reports a changed string as restored (3 of 6 offsets corrupted).
8. **PartDesign no longer marks or renumbers links.** Pad grow keeps `Edge1..4` valid (audit CLEAN); pad shrink leaves the fillet Invalid with unmarked links (`GeoFeature.cpp:117-128` path not reached; `probe_tnp.py`). The guard still protects: `RealFailureThroughTheBridgeTest` shows the bridge refuses the shrink and rolls back (pad Length restored, fillet valid).
9. Part `Compound` carries an element map; the 3MF writer names objects; `STEP` write error text is `Error writing to file` (`TopoShape.cpp:926-943`, `Base/Exception.cpp:328`); an undone sketch is a new shape (cache miss) so its digest differs while the record matches on mass properties; the fingerprint cache differs from a fresh digest right after a pad; `solve()` rewrites `Geometry` and touches the sketch (`SketchObjectConstraints.cpp:164-170`); a sketch's `Shape` holds a face for a closed profile.

## Product changes

| Change | Red on the old code |
|--------|---------------------|
| `render_probe.py`: offscreen builds the scene from tessellated faces and edge lines (`_shape_subgraph`); GUI mode keeps `subgraphFromObject`; honours `DefaultShapeColor`; stock material from `App/Material.cpp:308-315` | 40 `test_screenshot` errors + 5 e2e (baseline) |
| `exports.py` `_3MF_OBJECT_TAG` accepts `name="…"` | 3 `MultiObjectExportTest` errors "3MF holds 0 objects" (baseline) |
| `verify.py` `read_sketch` purges the Touched flag a solve set | `test_should_leave_geometry_and_state_unchanged_when_a_solved_file_sketch_is_verified` (baseline) |
| `script_exec.py` + `shim.open_application_transaction`: change to another document stays undoable | `OtherDocumentTest` 2 errors (baseline) |

Mutants (each applied to the working tree, run in the container, reverted): extra light in the subgraph -> 3 failures; snapshot restore no-op -> 6; 3MF old regex -> 3 errors; no application transaction -> 2 errors; no `purgeTouched` -> 1; plant `abort_restores_nothing` made a real abort -> 4. Logs `mut_*.log`. Mutant to the tests that caught it: extra light -> `test_should_add_no_light_when_a_solid_is_built`, `test_iso_tone_is_pinned`, `test_every_camera_renders_a_face_inside_the_tone_band`; snapshot restore no-op -> `test_a_snapshot_restore_of_a_body_document_is_proven_on_mass_properties` and the four `…prove_a_snapshot_restore…` tests; 3MF regex -> the three `MultiObjectExportTest` tests; no application transaction -> the two `OtherDocumentTest` tests; no purge -> `…solved_file_sketch_is_verified`; plant made a real abort -> `…abort_leaves_the_varset_changed`, `…aborted_shapeless_delete_leaves_shapes_equal`, `…varset_holds_a_python_object`, `…snapshot_restore_leaves_the_varset_changed`.

## Test changes (Q2): one row per changed expectation

| Test | Change | 26.3 evidence |
|------|--------|---------------|
| `test_mutation_protocol` (4 tests) | `UndoMode = 0` op replaced by `abort_proof_mismatch` plant; op renamed `_add_then_fail` | `DocumentPyImp.cpp:975-983` |
| `test_feature_parameters` Rollback x2, StateProbeScope, `test_feature_expressions`, `test_set_parameters_placement` x3, `test_object_delete` Rollback | `UndoMode = 0` + mocked `enable_undo` replaced by `abort_restores_nothing` (abort commits; real read-backs see the leftover) | same |
| `test_feature_parameters` NoChange, `test_script_exec_bracket` zero steps, UndoNote | `UndoModeDocument` stand-in reports UndoMode 0 (the product branch for a build that reports 0 stays tested) | same |
| `test_document_undo` Refusal x2 | `clearUndos()` empties the stack | `Document.cpp:755-767` |
| `test_document_undo` byte-divergence x3 | divergence planted in the serializer; new test for the real 26.3 case (digest equal) | probe `probe_undo4.py`: after undo digest differs only when the cache misses |
| `test_g2_driver` undo | digest of the undone sketch differs; `matches_pre_op` still True | `probe_g2.py` (cached_hit False for the sketch after undo) |
| `test_confirm_gate` replay | fresh digests both sides, fresh read before the preview | `probe_digest.py` (cached 0f55e13e… vs fresh 779c183a…) |
| `test_feature_part`, `test_object_delete`, `test_sketch_tools` cleanups | removal in a committed `cleanup` transaction | `probe_remove.py`, `probe_common2.py` |
| `test_export_tools` x2 | message `Error writing to file` | `TopoShape.cpp:926-943` |
| `test_assertion_primitives` tie | compound through a BRep round trip (no element map) | `probe_tie.py` (compound faces `Face1;:H,F`) |
| `test_tnp_guard` LayerOne x2 | marked `?Edge1` state planted by writing it into `Base` | `GeoFeature.cpp:117-128`; 26.3 leaves links unmarked (`probe_tnp.py`) |
| `test_tnp_guard` SupportFollow | now asserts CLEAN / PASS layer 2 for all four edges; break-on-unresolved is `test_a_reference_that_stops_resolving_is_broken_at_layer_one` | `probe_tnp.py` (grow keeps Edge1..4) |
| `test_feature_expressions` Closure | asserts no step (undo list unchanged, `undo_steps` 0) | `Document.cpp:290-293, 455-482`; `probe_closure.py` |
| `test_script_exec_bracket` undoes-one | script opens its own transaction after `doc.undo()` | `Document.cpp:204`; `probe_script.py` |
| `test_feature_parameters` code points | 8192-character blocks, one document each | `probe_string.py` (finding 7) |
| `test_screenshot` | provider stub; visibility-restore test plants the un-hide the GUI `attach` does | `ViewProviderDocumentObject.cpp:360-363` |

Not changed: the sketch interior test (outline only), the pinned iso tone 126.8 (still within 6 on the new scene), `test_tnp_guard` Layer tests other than the above.

## Re-capture (Q7)

| Reference | Old | New | Cause |
|-----------|-----|-----|-------|
| leg id | `1.1.x` | `26.3` (ci.yml, runner, scorers, gates, tests, README) | version compare is major.minor |
| `frames-reference.json` `freecad_version` / `leg` | `1.1.0` / `1.1.x` | `26.3.0` / `26.3` | run `g3r-2026-12-09-26.3` |
| frames `entity` `pocket-before-pad#reverted` | `#78:1;:H490,F` | `#78:1;:Hc31,F` | naming hash |
| `hole-on-wrong-face#reverted` | `#32:1;:H38e,F` | `#32:1;:H1164,F` | same |
| `control-equivalent-step-order` | `#78:1;:Hffc,F` | `#78:1;:Hbb6,F` | same |
| `blind-hole-made-through#reverted` | `#32:1;:Hf5,F` | `#32:1;:H366,F` | same |
| frames, all other fields (origin, axes, units, ref) and the other 10 entities | — | byte-equal | none changed |
| `validators.yaml` `spec_assertions` | sha ec64cb67…, run `g3r-2026-11-24-1.1.x`, 10/10, 0 false alarms | sha 02fd7c0e…, run `g3r-2026-12-09-26.3`, 10/10, 14 controls clean | measured on 26.3 |
| `assertions`, `verify_sketch` (G2) | sha b417250a…, 76f9bc2a… | 96718f82…, ab748ae9…; sensitivity 8/8, 3/3, 5 cases NOT DRIVEABLE as before | scorer on 26.3 |
| `verify_shape` (G0) | sha d66cbe42… | 6dcc8744…, 11/11, 0 false alarms | `verify.py` changed |
| `verify_render_tone` | rerun on host | 6/6, 8 controls clean | render sources changed |
| testcases / README / test-plan labels `FreeCAD 1.1.x`, `1.1.4` | 382 + 14 | `FreeCAD 26.3` | label |
| Windows install folder `FreeCAD 1.1` (README, probe README, e2e harness doc, `time_mutation_overhead.py`) | `FreeCAD 1.1` | `FreeCAD 26.3` | UNVERIFIED (no Windows host); the user-data form `%APPDATA%\FreeCAD\v26-3` is verified from `ApplicationDirectories.cpp:500-505` and `:382-389` |

**Left as measured on 1.1.x, to be re-captured by the UAT run (not re-measured by me):** `tests/uat/runner/pixel.py:23` SOLID_FRACTION and `pixel_faults.py:29` (Windows 1.1.4 captures at ratio 1.25), `tests/uat/probe/snapshot.py:50` widget size, the sub-element names in test cases (`Edge3 on 1.1.4`, `Face6 on FreeCAD 1.1.4`), `.knowledge-base` "confirmed on 1.1.4" GUI action notes, `benchmarks/g2/fault-injection/planted_ops.py` UNDRIVEABLE reasons ("measured on 1.1.0"), `tests/external` synthetic fixtures (`freecad_version: "1.1.4"`), `features.py` comments "probed on 1.1.4". Evidence they still hold: the G2 scorer classifies the same cases the same way on 26.3.

## Render cost and baselines (Q4)

Per-call cost in the container (`probe_render_cost.py`, 800 x 600, iso): capability probe once 0.60 s; first render 0.36 s; later renders 0.027-0.042 s for a box and for box + cylinder. (Earlier feasibility probe `probe_tess.py`: 0.49 s for the first 200 x 200 render.) Iso tone pinned at (126.8, 126.8, 135.5) (1.1.3 measurement): the new scene passes within the test's delta 6 with the stock material; the first attempt with the diffuse alone read 105.9 and was rejected.

## Decisions and deviations

- Plan item 8 (full UAT) moved to the verifier (leader, plan approval).
- Render: option C (user): no `showMainWindow`, no `os._exit`.
- `test_g2` / `document_undo` byte divergence is planted, not natural, on 26.3.
- The leg id rename touches `ci.yml` artifact names (`g0-4-26.3`, `g3-e3-26.3`).

## Not verified

GitHub Actions run (conda `freecad=26.3` legs, canary `gh` + AppImage + `pip --target`); full UAT on 26.3; Windows/macOS user-data folder (macOS form unverified); `planted_ops.py` narratives; the `.knowledge-base` GUI notes; whether `Fit All` is still a toolbar click only (test-plan wording kept); offscreen screenshots of Points::Feature, FEM meshes, vertex-only shapes and datum planes (not drawn); per-object colour and transparency in offscreen screenshots (only `DefaultShapeColor` is honoured).

## Review (round 1)

Lenses (no `name` for a teammate, identified by prompt): Blind Hunter (opus, high), Edge Cases Hunter (opus, high), Verification Gap Finder (sonnet, medium). All three ran on commit 2aaee610. Triage:

| # | Lens | Finding | Outcome |
|---|------|---------|---------|
| E1 | Edge, high | Canary In-FreeCAD suite: AppRun exports `QT_QPA_PLATFORM=xcb`, the runner has no display, Qt aborts | Patched: suite runs under `xvfb-run` with software GL, as the ci.yml render leg. UNVERIFIED until CI |
| E2 | Edge, med-high | `setActiveTransaction` reaches only the active document (`AutoTransaction.cpp:59-66`); my product fix worked only because the other document was active | Patched: product books the script transaction on each other open document (`shim.open_transactions_on_other_documents`, `commit_transactions`), skipping a document with a pending transaction. New test `…When_the_target_is_the_active_one`, red on the old code (m4 mutant: 3 errors) |
| E3 | Edge, med | A GUI command's booked transaction on another document could be committed | Patched by the same skip of a pending document |
| E4/E9 | Edge, med/low | No active document / script switching the active document leave an app-level transaction | Gone with E2 (no application transaction any more) |
| E5 | Edge, med | `face.tessellate` raising fails the whole screenshot | Patched: the face is skipped, as an edge is |
| E6 | Edge, low-med | Offscreen draws no App::Link, point clouds, vertex-only shapes, datum planes | App::Link: FALSE on 26.3: a link has its own `Shape` at the link placement (`probe_link.py`: bbox 30..40 for a box linked at x=30), so the offscreen path already draws it. Tests added: link renders like the box moved by the link placement (pixel-equal), hidden link out of the default set, framing box at the link placement. Points, vertex-only shapes and datum planes stay accepted findings (see Not verified) |
| E7 | Edge, low-med | Offscreen ignores per-object colour and transparency (GUI path does) | Accepted, finding: headless and GUI screenshots of coloured parts differ; only `DefaultShapeColor` is honoured |
| E8 | Edge, low-med | Per-face/edge Python loops on large shapes | Accepted: measured 0.03 s for a box; no large-model measurement (not verified) |
| E11 / B3 | Edge, Blind | `purgeTouched` in `read_sketch` could hide a real geometry move | Patched: purge only when a bbox signature of every geometry is unchanged. A move that keeps every bbox (swapped endpoints) would still be purged: accepted, noted |
| E12, B13 | Edge, Blind | Canary: `[0]` tag without Linux asset, `null` tag, token inline, no `permissions` | Patched: jq `// empty`, workflow `permissions: contents: read`. Inline token kept (the pin test forbids step `env`) |
| E13 | Edge | Canary `PYTHONPATH` puts pip dependencies before the AppImage's | Accepted, UNVERIFIED until CI |
| E14 | Edge | `_installed_packages` miscounts short options | Accepted: it can only give a false red |
| E15 / B15 | Edge, Blind | 3MF tag regex needs the `id`, `type`, `name` order of `Writer3MF.cpp:125-128` | Accepted |
| B1/E10 | Blind, Edge | `doc.undo()` inside a script drops the booked transaction; later writes record no step | Accepted: `script_exec` is observe-only, the note "no undo step" shows; the test opens its own transaction |
| B2 | Blind | No abort path for the application transaction | Moot after E2 |
| B4 | Blind | Pending `Delete` transaction joins the next bracket | Deferred-work entry (leader decision) |
| B5 | Blind | Long multi-byte strings corrupt silently on save | Finding 7; upstream; the rollback report is tested |
| B6 | Blind | Two tests say opposite things about digests after undo | Different fixtures: `document_undo` pads through `run_mutation` and the cache holds the old bytes' entry; the g2 case reopens a fixture and the sketch misses the cache. Both are measured (`probe_undo4.py`, `probe_g2.py`) |
| B7 | Blind | `UndoModeDocument` returns `[]` at mode 0, so `undo_steps == 0` is partly given | Accepted: it models a build that records nothing, the branch under test |
| B8 | Blind | Frame `entity` carries a hash that changes | **Real**: the same entities read `:H366` and `:He9a` in two runs of one build. Patched: `comparable_frame` ignores `:H<hex>`; unit test; reference rewritten from the latest run |
| B9 | Blind | Tessellation may change shape bytes | Covered by `test_render_is_read_only_fingerprint_unchanged` (passes) |
| B10 | Blind | Fingerprint cache differs from fresh after a pad | Cache behaviour of the product, unchanged; not a defect in the normal flow (the gate uses the cache on both sides) |
| B11 | Blind | TNP layer one tested on planted markers | New test `…flag_the_invalid_fillet_at_layer_zero…` runs the audit on the real 26.3 state |
| B14 | Blind | `abort_restores_nothing` never restores the binding | Patched (`finally` rebinding when the wrapper is still bound) |
| B15 | Blind | `test_render_probe` fake changed to `showMainWindow` | Reverted to the original (the probe calls `setupWithoutGUI` again) |
| V1 | Verification | Q7 table absent | This report |
| V2 | Verification | G2 `BARS NOT MET` | Same classification as the committed file: unscored `run_mutation` and `verify_sketch`, five cases NOT DRIVEABLE. Baseline on 1.1.x not re-run (no 1.1 image) |
| V3 | Verification | Mutant to test mapping | Added above |
| V5 | Verification | Guard detection on real 26.3 state | New layer-zero test (B11) |
| V6 | Verification | Rollback test asserted too little | Patched: `SPEC_FAILED` and "could not be proven" asserted when not rolled back |
| V7 | Verification | No render cost line | Added: first render 0.36 s, later 0.03 s; no leak test beyond the full-suite run |
| V9 | Verification | No break-once log for the pin test | Done by hand (3 mutations red, then restored); no log kept |

### Round 2 (three new lenses on 2aaee610..HEAD: Blind opus/high, Edge opus/high, Verification sonnet/medium)

| # | Lens | Finding | Outcome |
|---|------|---------|---------|
| V-m7 | Verification, high | Link mutant m7 survived | Not a gap in the tests: on 26.3 an `App::Link` has its own `Shape` at the link placement (`probe_link.py`), so there is no link code to mutate; m7 mutated nothing real. E6 (round 1) was false for 26.3; link tests kept as regression tests; no product change |
| V-run | Verification, med | No full run after the HEAD tests | `full5.log`: 1548 run, OK, exit 0, on an image rebuilt after the last product edit |
| V-E5 | Verification, med | Tessellate skip untested | New test with a planted meshing failure; mutant m9 red |
| V-E3 | Verification, med | Pending-transaction skip untested | New shim-level test; mutant m8 red |
| V-B3 | Verification, med | Signature guard untested | New test (stable until geometry changes); mutant m10 (constant signature) red |
| V-V6 | Verification, med | Rollback branch could be skipped | Test now also asserts at least one offset made the proof refuse |
| B-1 | Blind, med | Link render test could pass on two null images | Asserts the image is not null and not blank |
| B-4/E-12 | Blind, Edge | Target found by object identity (wrapper) | Patched: compared by `Name` |
| B-5/E-5 | Blind, Edge | Signature `None == None` fails open; bbox misses swapped endpoints | Patched: purge only with a readable signature. Swapped endpoints / arc direction: accepted, noted |
| E-3 | Edge, med | Comment named the wrong mechanism for `;:H<hex>` | Patched: it is the owner object tag (`ElementNamingUtils.h:67`, `ElementMap.cpp:680-692`); regex takes a negative tag; `#<hex>` stays compared (equal in both measured runs) |
| E-9 | Edge | Plant `finally` could mask a failure | Patched (try/except) |
| E-10 | Edge | Canary test did not check xvfb or `permissions` | Two tests added |
| E-1 | Edge, HIGH | Booking another document drops a person's booked-but-empty GUI edit (HasPendingTransaction is only true after a change; Python can read a booking only for the active document) | **Not fixed, escalated**: same AD-5 decision as the deferred pending-transaction entry. The risk existed with 1.1's application transaction too. Leader decision needed on whether script_exec may book other documents in GUI mode |
| E-2 | Edge, HIGH | `commit_active_transaction` still runs after every script and commits a person's active transaction | **Not fixed, deferred entry written** (second entry). Two existing tests patch it to test the commit-failure phase; removing it needs the AD-5 decision |
| E-6/7/8, B-2/7/8/9 | Edge, Blind | Other documents commit before the target recompute; transaction-description entries leak; commit can silently skip; open before `try`; broad `except` in `commit_transactions` | Accepted, low |
| E-11 | Edge, low | A face that fails to mesh is not reported | Accepted |

Mutants after round 2: m4 3 errors, m5 1, m8 1, m9 1, m10 1 (all red); logs `mut_*.log`. Final numbers: full `run_tests.py` 1548 run OK exit 0 (`full5.log`); e2e 29/29; edge 14/14; host `pytest tests/external` 17 failed = Appendix A, 2130 passed.

## Round 3 (triage `triage-14-3b-r3.md`)

| Row | Fix | Red / green |
|-----|-----|-------------|
| R3-1 | `test_should_keep_the_touched_flag_when_a_solve_moves_the_geometry` (real sketch, a `solve` that writes a line back) | mutant m11 (delete the signature compare) red: 1 failure; green on the code |
| R3-2 | the three `abort_proof_mismatch` tests in `test_mutation_protocol` assert the document after the restore is not the original | mutant m2b (no-op snapshot restore) now red: `test_hash_mismatch_escalates…`, `test_snapshot_restore_preserves_the_document_label`, `test_rollback_deletes_the_snapshot_on_both_proof_paths`, plus `test_a_snapshot_restore_of_a_body_document…`, the two rebind tests and the fillet test (7 failures) |
| R3-3 | `test_feature_tools` fillet test ported from the `enable_undo` patch + `UndoMode = 0` to `abort_restores_nothing`; renamed | killed by m2b (`…restored_from_snapshot`); green on the code |
| R3-4 | `fcb_py.sh`, `run_mcp_e2e.container_addon()` and `uat_watchdog.default_workdir` fail closed on empty `fcb-freecad userdir` output | three new tests, each red on the old code by construction (they assert the error) and green now |

RT-4 (diagonal flip passes the bbox guard) and RT-6 (GUI render path has no automated test) accepted. RT-5: an owner-tag change is hidden by the `:H<hex>` strip in the frame comparison (the `#<hex>` and the other frame fields stay compared); not verified beyond that.
Round 3 evidence: targeted infc modules in the container through a private path (`/tmp/fcb-infc-b3`, `infc_b3.sh`): `b3b.log` verify_tools + mutation_protocol + feature_tools + script_exec_bracket OK. Host: ruff clean, 5 scripts OK, `pytest tests/external` 17 failed (Appendix A) / 2133 passed. The first m11 run read stale bytecode and passed; the re-run is red.

## Round 4 (UAT D-1, triage `triage-14-3b-r4.md`)

Base 36079e14. Fix: `_POSITIVE_DATUM_TYPES` in `src/freecad_buddy/usecases/sketches.py` now holds `Distance`; `_NONZERO_DATUM_TYPES` and its branch are gone. A non-positive `Distance` raises `ValidationError` (`INVALID_INPUT`) before the transaction, in `sketch_set_datum` and `sketch_add_constraint`. No post-solve check, so no new lens round (product change under 40 lines).

26.3 sign table (planegcs, `docs/references/FreeCAD/src/Mod/Sketcher/App/planegcs/Constraints.cpp`):

| Distance form | Signed? | Source |
|---------------|---------|--------|
| point-to-point, line length | no (`norm - distance`) | 695-698 |
| arc length | no (`arc length - distance`) | 3208 |
| point-to-circle | no (branch flips on the sign) | 3135-3137 |
| point-to-line, circle-to-line | no (`std::abs(distance)`) | 893-897, 3063-3066 |
| circle-to-circle | signed gap | 2930 |
| `DistanceX`, `DistanceY` | signed, stay legal | n/a |

Circle-to-circle stays legal: `_is_circle_gap` (both elements whole circles or arcs, no point positions, `Sketch.cpp:2326-2338`) skips the guard in `sketch_set_datum`. `test_a_circle_to_circle_gap_accepts_a_negative_value_and_is_met` (-4 mm, centre distance 6) is red on 03208e46 (refused) and green after. `sketch_add_constraint` cannot build that form, so it still refuses a negative Distance.

| Row | Test | Red on 36079e14 / green |
|-----|------|-------------------------|
| R4-1 | `test_a_non_positive_point_to_point_distance_is_rejected_before_the_bracket`, `test_a_non_positive_edge_length_is_rejected_before_the_bracket` (set_datum and add_constraint, -5 and 0) | red: `ValidationError not raised` at value=-5.0, both tests; green after |
| R4-1 guards | `test_a_positive_distance_change_still_applies`, `test_a_signed_axis_offset_datum_change_to_a_negative_value_is_met` (DistanceX -5 met, `getPoint.x == -5`) | pass on both |

The old test `test_a_distance_datum_accepts_a_negative_value_and_rejects_zero` asserted the defect and is replaced.
Evidence: container, private path `/tmp/fcb-infc-b4`: `DatumSignRuleTest` + `SetDatumTest` 12 OK; whole `test_sketch_tools` 107 OK. Host: ruff clean, 5 scripts OK, `pytest tests/external` 17 failed (Appendix A) / 2133 passed.
Not verified: UAT TC-03-15 on the rebuilt image (leader and verifier).

## Round 5 (UAT D-2)

R5-1: the profile sketch stayed visible after pad, pocket, revolve and hole. On 26.3 a closed visible sketch draws as a filled face, so a through hole looked closed.

Fix (`src/freecad_buddy/usecases/features.py`): `_extrude_tool` op (pad, pocket), `feature_revolve` op and `feature_hole` op now call `hidden = _hide(document, [profile])` and return `[feature.Name, body_obj.Name, *hidden]`, the same as loft and sweep. The hide sits inside the mutation bracket, so a rollback or undo restores the sketch. The `_hide` docstring says "a feature" now. Hole consumes its sketch the same way, so it is included.

| Test (`tests/infc/test_feature_tools.py`) | Red on f9f0ec30 / green |
|---|---|
| `PadTest.test_Should_hide_the_profile_and_show_the_pad_When_a_pad_commits_and_show_it_on_undo` | red (profile Visibility True) / green |
| `PocketTest.test_Should_hide_the_profile_When_a_pocket_commits` | red / green |
| `RevolveTest.test_Should_hide_the_profile_When_a_revolve_commits` | red / green |
| `HoleTest.test_Should_hide_the_profile_When_a_hole_commits` | red / green |
| `PadTest.test_Should_keep_the_profile_visible_When_a_pad_fails_and_rolls_back` | pass on both (guard) |

Red run: PadTest, PocketTest, RevolveTest, HoleTest, 37 tests, `FAILED (failures=4)`. Green run: 37 tests OK. Whole infc suite in the container (`/tmp/fcb-infc-b5`): `Ran 1558 tests ... OK (skipped=1)`, so no `changed` or post_verify expectation moved. N-09 closed in `deferred-work.md`.
Host gates: ruff clean, 5 scripts OK, `pytest tests/external` 17 failed (Appendix A), 2133 passed.
Not verified: UAT TC-04-05 and TC-03-15 on a rebuilt image (verifier).
