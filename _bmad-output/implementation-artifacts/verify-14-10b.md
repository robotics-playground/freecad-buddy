# Verify 14.10b: failure-path early exit, CAP-7 typed-call timing, D2 fingerprint-cache drift

Verifier: independent, claude-opus-5-5, effort medium. Branch `feat/gui-responsiveness-14-10b`, head `2e0064a0` (code `ba9ad6f1`, registry `c3355200`), base `b7637ab1`. Contract: spine AD-5, AD-6, AD-24, AD-38. Criteria: decision 53 conditions (no separate quality bar). Spec `spec-14-10b-failure-path-cap7-cache.md`, builder record `build-14-10b.md`, 14.10 basis `verify-14-10.md`.

Evidence (not committed): `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy/2b4440c7-3879-4cfc-9da2-88c11288d765/scratchpad/evidence/`.

## Verdict

**PASS.** Every decision 53 condition holds at head. All 5 mutants die. No defect in product code. Two record notes (N1, N2) and one process incident (N4) below.

## Installed addon

`git archive 2e0064a0` export vs the container's `Mod/FreeCADBuddy/freecad_buddy` and the managed venv `site-packages/freecad_buddy`: 83 `.py` files each, md5 equal for all 83. `git diff 2e0064a0 HEAD -- src tests benchmarks scripts` is empty (HEAD `bb8212d0` adds docs only). No rebuild needed.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| Ruff | `uv run --project <repo> --no-sync ruff check .` on the export | `All checks passed!` |
| 5 script checks | `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | rc 0 each |
| External | `pytest tests/external -q`, export, `PYTHONPATH=<export>/src` | `15 failed, 2515 passed, 6 skipped`; the 15 = `test_fcb_cua_wrapper` 13 + `test_fcb_py_wrapper` 2 (known host failures) |
| Full infc | `freecadcmd tests/run_tests.py` on a private head copy `/tmp/fcb-verify-1410b/head` in `fcb-desktop` | `Ran 1808 tests in 217.771s` `OK (skipped=1)` rc 0 |
| Targeted infc, head | `infc.test_fingerprint_link_cache infc.test_mutation_protocol` | `RESULT ok=True run=99` |
| Sweep e2e | `scripts/automation/run_mcp_e2e.py` (host uv, H1 in container) | rc 0, `29/29 checks passed` |
| Sweep edge | `scripts/automation/run_mcp_edge_cases.py` | rc 0, `14/14 edge checks passed` |
| ci.yml stub legs | `runner.py --gate G0/G1/G3 --stub` | rc 1 each (want non-zero) |
| `score_grader --check` | | rc 0 |
| g0-verdict | `emit_ci_evidence.py --run ci-2e0064a0 --leg 26.3 --green true --tests 30`; my `v-head-2` samples into `overhead/`; `runner.py run G0`; `runner.py ci-check G0` | `run G0` rc 1 `run G0: wrote 5 reports`; `ci-check` rc 0, `median 8.6 ms/mutation, n=20 (report-only: budget not fixed ...)`, `gate G0 ci-check: PASS` |
| Registry == hasher | `runner._validator_src_hasher(name)` vs `validator_sha`, every entry | 12 entries, 0 mismatch (`verify_shape 701169bb…`, `fingerprint 8cf0d067…`, `run_mutation c7c41baa…`) |
| Scorer re-run | `fcb-py -u benchmarks/g0/fault-injection/score_verify_shape.py` in the container on a private head copy | rc 0, `planted=11 detected=11`; stdout byte-equal to the builder's `rescore.log` section except the `wrote <tmp path>` line; the written `validators.yaml` is identical to the committed one (`diff` empty) |

## Falsification

Each mutant is a copy of the head export (`src` + `tests`) under `/tmp/fcb-verify-1410b/<mutant>` in the container; targeted run `infc.test_fingerprint_link_cache infc.test_mutation_protocol` (99 tests).

| Mutant | Change | Result |
| --- | --- | --- |
| M1 early exit on EQUAL | `_differs`: `return not bool(massprops_changed(...))` | killed: 12 fail + 1 error, incl. `EarlyStopProofTest` (3), `RollbackProofTest` (`test_should_prove_the_abort_without_a_restore_when_only_the_bytes_differ`, `test_raising_op_rolls_back_and_proves_it_by_rehash`, ...) |
| M2 early exit writes the cache | in `add`, before `raise _ExpectedMismatch`: `_ENTRY_CACHE[doc.Name] = dict(current)` | killed: 2 fail (`test_Should_stop_the_proof_pass_at_the_first_changed_object_...`, `test_Should_stop_without_a_cache_write_When_a_link_entry_differs`) |
| M3 compound wrapper removed | delete `Part.Compound([shape])` in `_serialize` | killed: the 3 `PlainEntryDriftTest` tests fail (box + `App::Link` array, Pad + `Part::LinkArrayPolar`); external `test_Should_create_fingerprint_temp_inside_workdir_When_the_binary_serializer_is_used` fails (`1 failed, 7 passed`) |
| M4 wrapper changes live geometry | in the plain-entry loop: `_w = Part.Compound([shape]).copy(); _w.scale(1.001); obj.Shape = _w` (try/except) | killed: 47 fail + 1 error; all 3 `SavedShapeTest` tests fail (saved geometry/element map, state/undo count, reopen `massprops_equal`) |
| M5 cache write kept on the failure path | `_prove_rollback`: `fingerprint(document, fresh=True)` (no `expected`) | killed: `test_Should_stop_the_proof_pass_at_the_first_changed_object_When_the_abort_keeps_a_change` |

## Criteria map (decision 53)

| Criterion | Result | Evidence |
| --- | --- | --- |
| (c) Proof outcome, record and checks unchanged; only fingerprint #1 stops early | PASS | Code: `_prove_rollback` keeps the AD-5 order; `None` only adds a guard before the same conditions. An early stop needs a mass-property difference, so both `fingerprints_equal` and `massprops_equal` would fail anyway. M1/M5 die. Live run below: fp #1 `stopped_early` in 0.14 s, fp #2 full (89 entries), `rolled_back_via_snapshot` |
| (d) cached == fresh after a link | PASS | infc `PlainEntryDriftTest` 3/3; live D2 run below |
| (d) Fingerprinting changes no saved geometry, mass properties or element map | PASS | infc `SavedShapeTest` 3/3, and M4 shows the tests catch a live-geometry change; live run: box mass properties, inertia matrix, vertices, `State` unchanged |
| (d) Save/reopen keeps an equal fingerprint | PASS | live: reopened digest equals the pre-save digest byte for byte (`e5a2ea86…`) |
| No overhead rise against 14.10 | PASS (within noise) | overhead table below |
| CAP-7: frozen median <= 40 % of unfrozen; fuse not rebuilt | PASS | 4.2 %; `frozen_fuse_rebuilt: false` |
| Full infc, sweeps, registry re-scored, registry == hasher | PASS | gates table |

## Live runs (container FreeCAD 26.3, pid 30853 then 31096)

Private copies only: `/tmp/fcb-verify-1410b/live/{fail1,cap7src}.FCStd`, sha1 `1b54c9c2…` = `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd`. The original reference document was never opened. All copies are deleted.

### (c) Failure path at head, n=1

Driver: private copy of the builder's `drive.py` + `instrument.py` (timeline path changed only), `BASE_EMULATION` off. Host load average about 4-6.

| Phase | s |
| --- | --- |
| snapshot | 2.86 |
| op recompute | 44.46 |
| abortTransaction | 4.78 |
| recompute after abort | 52.50 |
| proof fingerprint 1 | **0.14** (`stopped_early: true`) |
| restore (close + open) | 8.12 |
| proof fingerprint 2 | 29.15 (89 entries, `massprops_changed_vs_first: []`) |
| total, gate to audit | 142.18 |

Audit line: `rollback.rollback_proven = rolled_back_via_snapshot`, `rolled_back = True`, explanation `recompute left 1 object(s) invalid: seat_plug: Null shape`. The client saw `TIMEOUT` (`marshaled call timed out`) at 123.95 s and `bridge.busy` until 145 s, as in the builder runs; decision 53 records that 120 s is not reachable without an AD-5 change.

### CAP-7, n=2 each mode

Copy built by a private copy of `build_in_gui.py` (output path changed only) through `script_exec`, then the builder's `time_cap7.py` with n=2 (every sample changes the value: 0.7 -> 0.5 -> 0.7).

| Mode | Target | Call s | Status | Fuse rebuilt | `changed` n |
| --- | --- | --- | --- | --- | --- |
| warm-up (discarded) | 0.7 | 90.50 | OK | | |
| unfrozen | 0.5 | 74.75 | OK | yes | 6 |
| unfrozen | 0.7 | 72.00 | OK | yes | 6 |
| frozen | 0.5 | 3.14 | OK | no | 4 |
| frozen | 0.7 | 3.05 | OK | no | 4 |

Median unfrozen 73.38 s, frozen 3.10 s: ratio **4.2 %** (line <= 40 %). Builder: 97.25 / 5.16 s, 5.3 % (higher host load).

### Overhead, as ci.yml (`fcb-py measure_overhead.py --run <r> --host ci.yml/headless`), n=20 per run

Head `2e0064a0` and base `b7637ab1`, alternated in one container session, idle GUI FreeCAD with no document. Rounds 1-2 head first, rounds 3-4 base first. Fixture sha `48322c9255e0…`.

| Run | Median 4-phase ms | Min / max | gate fp | snapshot | fp after | post-verify |
| --- | --- | --- | --- | --- | --- | --- |
| head-1 (first) | 9.84 | 7.23 / 33.01 | 0.96 | 4.34 | 3.21 | 1.43 |
| base-1 | 8.11 | 6.81 / 10.51 | 0.88 | 3.12 | 2.70 | 1.33 |
| head-2 (first) | 8.60 | 6.43 / 10.44 | 0.88 | 3.54 | 2.75 | 1.40 |
| base-2 | 7.59 | 6.05 / 9.35 | 0.87 | 2.83 | 2.45 | 1.31 |
| base-3 (first) | 8.83 | 7.00 / 30.11 | 0.95 | 3.38 | 3.02 | 1.47 |
| head-3 | 8.24 | 6.35 / 10.54 | 0.91 | 3.14 | 2.77 | 1.40 |
| base-4 (first) | 7.78 | 6.11 / 8.86 | 0.88 | 2.97 | 2.39 | 1.39 |
| head-4 | 7.03 | 5.68 / 8.80 | 0.83 | 2.62 | 2.24 | 1.28 |

14.10 basis: 7.3 / 7.6 / 8.3 ms. The first run of each round is slower for both trees, and the snapshot phase (not touched by this story) moves with it: a position effect, not a code effect. Head when second: 8.24, 7.03 ms (in the 14.10 range); base when second: 8.11, 7.59 ms. Median of the 4 runs: head 8.42 ms, base 7.95 ms (+0.47 ms, below the run-to-run spread of 1-2.8 ms). No rise beyond noise.

### (d) D2 on a fresh document (GUI FreeCAD, typed tools + `script_exec`)

`document_create` -> `feature_part_primitive` box `Base` 10x20x30 -> fingerprint cached then fresh -> add `App::Link` `BoxArray` (`ElementCount 2`) -> fingerprint cached then fresh -> `document_save` -> `document_close` -> `document_open` -> fingerprint cached then fresh.

| Step | cached digest | fresh digest | `Base` brep_sha256 | `Base` volume / com / inertia | vertices |
| --- | --- | --- | --- | --- | --- |
| box | `e9332a6c…` | `e9332a6c…` | `52a747a1…` | 6000 / (5,10,15) / (650000, 500000, 250000) | 8, unchanged |
| after link | `e5a2ea86…` | `e5a2ea86…` | `52a747a1…` | same | same |
| reopened | `e5a2ea86…` | `e5a2ea86…` | `52a747a1…` | same | same |

The link call's bridge `fingerprint_after` is `e5a2ea86…` and its `changed` lists only `BoxArray*`, not `Base`. `Base` `State` stays `Up-to-date`. `query_mass_properties` after reopen: `Base` 6000 mm³, 6 faces, valid; `BoxArray` 12000 mm³, 2 solids, valid. Screenshot (iso) shows the box and its array copy offset 1 mm in X.

## Notes and defects

No product defect found.

- N1 (record): the builder's CAP-7 run used n=3, so the first frozen sample set 0.5 -> 0.5 (no value change, `changed_n` 0). It still passes on the two real changes (5.8 %). With n=2 every sample changes the value.
- N2 (record, overhead): `build-14-10b.md` reads the first head run (17.44 ms) as a load spike. My runs show a steady first-run-of-the-round slowdown for both trees; an A/B should alternate which tree goes first.
- N3 (observation, not a defect): after an early stop the in-place pass writes no cache. The cache for that document name then holds entries from an earlier pass until the restore proof (fresh) replaces it. Plain entries reuse only on `isEqual` (same TShape), and the restored document has new TShapes, so no stale reuse is possible there.
- N4 (process incident, mine): my first export copies included `tests/uat/run` (1 GB each, 6 GB in total) and filled the host disk (1.4 GiB free) and so the Docker VM disk for about 5 min. The first full infc run died on it (`No space left on device` in `SavedShapeTest`); the re-run is the one reported. FreeCAD stayed healthy. Lead informed at the time. Host disk is still near full (about 9 GiB free).

## Re-check at head 3cf7e524

- `src/` diff `2e0064a0..3cf7e524` is the `_serialize` comment only (`fingerprint.py`, +6/-3 comment lines; `ast.dump` of old and new files equal); registry diff is the `verify_shape` and `fingerprint` `validator_sha` lines only.
- Small export (pathspec excludes `tests/uat/run`, `docs/references`): registry == hasher 12/12, 0 mismatch (`verify_shape 85207ae5…`, `fingerprint cc43f378…`); `ci-check G0 --run ci-3cf7e524` rc 0 `gate G0 ci-check: PASS`; registry pin tests `-k registry` `10 passed, 1 skipped`, gate/harness/overhead modules `388 passed`.
- `score_verify_shape.py` in `fcb-desktop` at 3cf7e524: rc 0, stdout byte-equal to the builder's and to my 2e0064a0 run (except the `wrote <tmp path>` line); the written `validators.yaml` is identical to the committed one.

## End state

Container `fcb-desktop` running, FreeCAD pid 31096, `/healthz` OK, `document_list` empty. `/tmp/fcb-verify-1410b` removed. Nothing of mine running. Working tree: only this file added.
