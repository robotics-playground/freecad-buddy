# Build 14.10b: failure-path cost, CAP-7 typed-call timing, D2 fingerprint-cache drift

Branch `feat/gui-responsiveness-14-10b` from b7637ab1. Code commit ba9ad6f1, registry re-score c3355200, records in the commit after them. Scope: decision 52 (14.10 split), plan answers in decision 53. Contract: AD-5, AD-6, AD-24, AD-38. Spec: `spec-14-10b-failure-path-cap7-cache.md`. Evidence: `tests/uat/run/2026-12-11-s14-10b-probe/` (causes), `-c/` (failure-path timelines), `-cap7/` (CAP-7 copy and timing), `-overhead/` (A/B), `-gates/` (gates).

## Change

- `usecases/fingerprint.py`: `fingerprint(..., expected=None)`. Per computed entry (plain, null and link), `massprops_changed` against the entry of the same name in `expected`; a difference, or a name `expected` lacks, returns `None` at once with no cache write. `_serialize` takes the shape into a throwaway `Part.Compound([shape])` before it writes.
- `usecases/transaction.py`: `_prove_rollback` calls `fingerprint(document, fresh=True, expected=fp_before)`; `None` goes straight to the snapshot restore. The AD-5 order, the restore path, its record and every check are unchanged.
- Tests: infc `EarlyStopProofTest` (5), `PlainEntryDriftTest` (3), `SavedShapeTest` (3); external `test_session_workdir` asserts the compound call comes before the write.
- `benchmarks/_registry/validators.yaml`: re-scored in `fcb-desktop` (`score_verify_shape.py` 11/11; `score_g2_infc.py`).

## (c) Failure path: cause, cut, cost

Cause (measured, `instrument.py` timers through `script_exec`, `run1`/`run2` timelines): the in-place proof fingerprint hashed all 89 objects fresh (28.7 s, 29.1 s), then the proof failed on 5 objects (`clip_undercut`, `merge_slot`, `merge_slot_pattern`, `outer_channel`, `outer_channel_pattern`) and the record was thrown away. Recomputing this file on 26.3 changes upstream geometry, so the abort's recompute can never give back the stored shapes; `seat_plug` stays `Touched, Invalid`.

Cut: the proof pass stops at the first object whose invariants differ. Before/after in one session (`ab-phases.md`, base behaviour switched on in the live process by `BASE_EMULATION`, runs alternated; host load average about 10):

| Phase (s) | base 1 | new 1 | base 2 | new 2 |
| --- | --- | --- | --- | --- |
| gate fingerprint | 0.01 | 0.01 | 0.01 | 0.01 |
| snapshot | 3.11 | 3.80 | 3.46 | 3.20 |
| op recompute | 61.07 | 58.58 | 53.12 | 65.51 |
| post-verify | 0.13 | 0.13 | 0.10 | 0.14 |
| abortTransaction | 7.81 | 7.94 | 7.40 | 6.91 |
| recompute after abort | 71.43 | 69.51 | 68.46 | 68.79 |
| proof fingerprint 1 | 37.69 | **0.20** | 36.24 | **0.21** |
| restore (close + open) | 14.39 | 10.37 | 12.49 | 12.11 |
| recompute after restore | 0.01 | 0.01 | 0.00 | 0.00 |
| proof fingerprint 2 | 37.40 | 39.51 | 33.97 | 40.62 |
| total, gate to audit line | 233.08 | **190.20** | 215.29 | **197.58** |

Median total 224.2 s -> 193.9 s (-30 s, -13.5 %). Proof fingerprint 2 (a fresh pass of the restored document) is 4.4 s slower by mean (35.7 -> 40.1 s, +12 %); the compound timed alone accounts for 1.32 s of a fresh pass of this copy, and this host's load adds noise on top. Outcome on all runs: `rolled_back_via_snapshot`, the restored document equal on mass properties (fingerprint 2 changed list `[]`). The morning runs on the base image, at lower host load, were 163.9 s and 167.1 s (`before-phases.md`).

Why the call still misses 120 s: with AD-5 intact the floor is the op recompute + abort + recompute after abort + restore + restore proof. Morning numbers: 43.3 + 5.3 + 49.5 + 7.9 + 26.6 = 132.6 s, plus snapshot 2.5 s, about 135 s; with this fix the call needs about 136-139 s at that load. FreeCAD's own work (two full recomputes of the fins and fuse, 93 s, and the abort, 5 s) is 70 % of it. The only larger cut is a spine change: restore from the snapshot first when the op's recompute left objects invalid (about 85 s, but no in-place proof and the document's undo history lost). The leader offers it to the user at epic close (decision 53).

## (d) D2: cause and fix

Cause (`probe/d2_cause.log`): reading a link array's `Shape` builds a compound around the box's TShape and clears its OCC `Free` flag (BRep flag line `1100000` -> `0100000`); `exportBinary` writes the flag; `isEqual` stays true. Box hash `9f7120af` -> `07c26b95`, the verify-14-2 numbers.

Fix: a throwaway compound before every write, so the flag is always 0 (`probe/d2_freeze.log`: `07c26b95` before and after the link). Rejected: a shape copy (+6.4 s on a 22.3 s fresh fingerprint, +29 %, `d2_copy.log`); a cheaper compound (`Part.makeCompound`, `CompSolid`, `Compound.add` all map elements; clearing the wrapper's element map first costs 514 ms, `d2_compound_nomap.log`).

Cost of the fix (decision 53 asked for these numbers):
- The compound timed alone, per computed entry: 19 µs for a box; 313-390 ms for a 90,000-face solid (`mapSubElement` counts the sub-shapes on every call), about 5 % of that entry's serialize + mass properties; 1.32 s over all 89 objects of the reference copy (`d2_compound_cost.log`, `d2_compound_repeat.log`). A cache hit pays nothing. The end-to-end costs below are larger than this isolated figure.
- Overhead fixture, `measure_overhead.py` n=20 per run, base and new alternated in one container session (`-overhead/summary.log`): base 9.75 / 11.28 / 16.14 / 11.11 ms, new 17.44 / 10.25 / 9.78 / 9.87 ms (median four-phase sum). No rise; `fingerprint_after` 3.1-5.0 ms base, 3.2-6.7 ms new. The 17.44 ms run is slower in every phase, the snapshot included, which this story does not touch: a load spike. 14.10 basis on a quieter host: 6.7 ms (`fcb-py`) and 8.8 ms (conda).
- Success call that rebuilds the big fuse (`fp_after_ab.py`, headless, reference copy, after-fingerprint following a fin change and recompute, alternated): base 16.29 / 15.43 / 15.63 / 17.89 s (median 15.96), new 16.55 / 18.57 / 18.53 / 16.90 s (median 17.71). +1.75 s (+11 %) by median, measured end to end; the compound timed alone accounts for at most 1.32 s of it, and this host's load adds noise.
- Failure path, measured end to end in the same A/B: proof fingerprint 1 -36.8 s (37.0 -> 0.2 s by mean), proof fingerprint 2 +4.4 s (+12 %); net -30 s on the median total (224.2 -> 193.9 s).

Side effect (accepted in decision 53): a fingerprinted shape's top TShape stays non-free, as any link or compound user already makes it. An in-place `Shell.add` or `Face.addWire` on that shape then raises `OCCError TopoDS_Builder::Add` instead of editing the document's shape outside a transaction. Every digest shifts once at upgrade; a digest held across the upgrade reads as changed (safe direction). Full infc and both sweeps are green. `SavedShapeTest` pins that saved geometry, element maps, object `State` and `UndoCount` do not change.

## CAP-7 typed call

Copy (decision 52): built in the container GUI FreeCAD from a private copy of `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd` by `-cap7/build_in_gui.py` through `script_exec` (`recompute: false`): deletes `seat_plug` and its `InListRecursive` (`merger_head`, `print_layout`, `print_sensor_option2`, `sensor_option2`; the fuse is not among them), clears the touch flag of the 18 datum planes and taper sketches the deletion touched, saves under `/tmp` in the container. Why the clear: recomputing those datum objects on 26.3 makes `square_top` "multiple solids" and 10 objects after it fail (`settle.log`), which is not the CAP-7 subject. Never committed; the original reference document was never opened.

Timing: `-cap7/time_cap7.py`, one GUI session, image at ba9ad6f1. One discarded warm-up fin change (116.85 s, `OK`: the first rebuild of this copy on 26.3), then 3 unfrozen, `feature_freeze` of `sherpa_core_with_deck`, 3 frozen. The driver waits until `document_list` answers after each call.

| Mode | `right_fin_round_radius` | Call s | Status | Fuse rebuilt | Objects in `changed` |
| --- | --- | --- | --- | --- | --- |
| unfrozen | 0.7 -> 0.5 | 102.48 | OK | yes | 6 |
| unfrozen | 0.5 -> 0.7 | 97.25 | OK | yes | 6 |
| unfrozen | 0.7 -> 0.5 | 95.03 | OK | yes | 6 |
| frozen | 0.5 -> 0.5 (same value) | 5.14 | OK | no | 0 |
| frozen | 0.5 -> 0.7 | 5.16 | OK | no | 4 (fins) |
| frozen | 0.7 -> 0.5 | 6.07 | OK | no | 4 (fins) |

Median unfrozen 97.25 s, frozen 5.16 s: 5.3 % (line <= 40 %). On the two frozen samples that change the value, median 5.62 s: 5.8 %. The frozen fuse is in `frozen` and never in `changed`. **PASS** (decision 50 Q3). Settle time after each call 0.07-0.31 s. The first attempt (`timing-attempt1.*`) had no warm-up: its first call ran past 120 s at this host load and `document-suspect` refused the rest, so it gave no sample.

## Quality bar

| Item | Result | Evidence |
| --- | --- | --- |
| Early stop shown by an infc spy | PASS | `EarlyStopProofTest`: `_massprops` volumes `[1.0, 59400.0]`, stops at `Box`, never measures `Zenith`; cache object unchanged |
| Same result when nothing differs | PASS | record equals a plain fresh pass; bytes-only difference returns the full record |
| Snapshot path still proven | PASS | `rolled_back_via_snapshot`, after-digest = fresh fingerprint of the restored document, `massprops_equal` to `fp_before` |
| Mutant: stop on EQUAL entries | killed | `gates/builder-mutant-equal.log`: 9 failures in `EarlyStopProofTest` + `RollbackProofTest`; implementer's run 13 (`mutant-stop-on-equal.log`) |
| D2 red on base, green after | PASS | `gates/d2-base-red.log`: 3 `PlainEntryDriftTest` failures (box `9f7120af` vs `07c26b95`; Pad + `Part::LinkArrayPolar`); green in `builder-green.log` |
| Fingerprint leaves the saved model alone | PASS | `SavedShapeTest` (geometry, element maps with `Pad` non-empty, save/reopen `massprops_equal`, object `State` and `UndoCount`) |
| Overhead basis | PASS | section (d) |

## Gates (head c3355200)

| Gate | Result |
| --- | --- |
| `ruff check .` | All checks passed |
| `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | rc 0 each (`host-checks.log`) |
| External, `git archive` export, `uv run --project <repo> --no-sync`, `PYTHONPATH=<export>/src` | 15 failed, 2515 passed, 6 skipped; the 15 = `test_fcb_cua_wrapper` 13 + `test_fcb_py_wrapper` 2 (`external.log`) |
| Full infc, `fcb-desktop`, rebuilt image (installed == `src`, md5) | `Ran 1808 tests` `OK (skipped=1)` (`infc-full.log`) |
| Sweeps, rebuilt image | `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14 |
| Registry re-score | `score_verify_shape.py` 11/11; `score_g2_infc.py` rc 1 "BARS NOT MET" as at 14.10 (`fingerprint`, `run_mutation`, `verify_sketch` have no driveable planted case); new shas `verify_shape` 701169bb…, `fingerprint` 8cf0d067…, `run_mutation` c7c41baa…; only sha, run id and date lines changed |
| ci.yml g0 commands (`g0-gates.log`) | stub legs G0/G1/G3 rc 1, `score_grader --check` rc 0, `run G0` wrote 5 reports, `ci-check G0` PASS (it also fails on any stale registry entry, so registry == hasher for every entry) |

## Review

Three fresh lenses (Blind Hunter opus/high, Edge Case Hunter opus/high, Verification Gap sonnet/medium); 15 rows in the spec's triage log. Patched: two docstrings (the tag check runs only when the in-place pass completes; the "no proof can pass" claim holds for records this code computes), the `SavedShapeTest` element-map assertion and docstring, a test that fingerprinting leaves object `State` and `UndoCount` alone, the external compound-before-write assertion, `Should ... When ...` names. Deferred (deferred-work.md): verification-design §1.2/§2.3 drift; tessellation still clears sub-shape `Checked` flags (cached != fresh after a shape is first meshed, safe direction, pre-existing).

## Smell check

- Long Parameter List: `fingerprint` gains one optional parameter; accepted (one caller, AD-6 keeps one implementation).
- Primitive Obsession: `None` as "stopped" return; accepted (private use by `_prove_rollback`, documented).
- Speculative Generality: `expected` works with `fresh=False` too, which no caller uses; accepted (no extra code for it).
- Long Method: the entry loop moved into `_entries`; `fingerprint` got shorter.
- Shotgun Surgery, Feature Envy, Data Clumps, Divergent Change, Duplicated Code (the comparison reuses `contracts.massprops_changed`), Large Class, Message Chains, Dead Code: none found.

## Open for the leader / user

- AD-5 "restore first" option (about 85 s instead of about 136-139 s on the reference copy), offered at epic close.
- Tessellation drift of sub-shape flags (deferred).
- `scripts/automation/time_freeze.py` counts a `bridge.busy` reply as a sample and runs into `document-suspect` after a timeout; this story used its own driver (`-cap7/time_cap7.py`) and did not change the committed script.
- Timings ran with a host load average of about 9-10 (other work on the Mac); every comparison here is same-session and alternated.
