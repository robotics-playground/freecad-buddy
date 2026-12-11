# Build 14.10: bridge overhead budget leg in the harness

Branch `feat/gui-responsiveness-14-10` from 53b7efe0. Code commits f5292696 (b), 9320c0a7 (a), 021b2472 (CAP-8 core), 38abb1b4 (ci ordering); records in the commit after them. Contract: AD-24, AD-5, AD-6, AD-27; validation-harness-design §3.3; project-structure §5.1. Scope: decision 52 (CAP-8 core + items a and b; items c, d and the CAP-7 typed call go to Story 14.10b). Spec: `spec-14-10-overhead-budget-leg.md`. Quality bar: `quality-bar-14-10.md`. Evidence: `tests/uat/run/2026-12-11-s14-10-impl/` (implementation runs) and `tests/uat/run/2026-12-11-s14-10-gates/` (final gates at 38abb1b4).

## Change

- `usecases/phase_clock.py` (new, stdlib): `collect()` (ContextVar sink, durations in ms, a repeated phase adds up) and `phase(name)` (does nothing without a sink). Phases: `gate_fingerprint` (`confirm.gate_mutation`), `snapshot` (reference snapshot, state probe, `saveCopy`), `recompute` (`document.recompute()` in `recompute_and_verify`), `post_verify` (written references, recompute check, `post_verify`), `fingerprint_after` (success path only).
- `benchmarks/overhead/`: `reference.FCStd` (10,457 bytes; Body = 40x20x10 plate with an r4 hole, plus one `App::Link` to it; built by `build_reference.py`; manifest `_registry/provenance/overhead-reference.yaml`), `budget.yaml` (`budget_ms: null`, `fixture_sha256` 48322c92…, `host: ci.yml/headless`, `op: sketch_create`, `n: 20`), `measure_overhead.py` (sha check exit 2, `document_open` on a temp copy, 1 warm-up + n `sketch_create`, `samples.json` under `gate-artifacts/g0/<run>/overhead/`; `--inject-slowdown-ms` patches `transaction.fingerprint` in that process only).
- `benchmarks/harness/overhead.py` (new, stdlib): budget parser (rejects unknown, repeated, malformed keys), medians, two-line banner with n, leg (e). `verdict.compute_verdict(..., overhead_budget)` adds leg e; `runner.py verdict` / `ci-check` run it for G0 and print the banner.
- `ci.yml`: `headless` measures last (after the G3 replay and its upload) and uploads `g0-overhead-26.3`; `g0-verdict` downloads it into the run dir before `ci-check`. Every step stays blocking (`test_ci_workflow`).
- Item (a): `benchmarks/harness/main_guard.py` re-runs a `__main__` script under its file stem with its opt-in flag set. Applied to the four scripts proven to fail (below) and to the two new overhead scripts. `runner._VALIDATOR_SOURCES` gains `verify_export_stl`, `verify_export_3mf`, `verify_render_tone`. Registry re-scored in `fcb-desktop` through the real scorers: export sha 11e78454… (stale at base since 14.7b), `run_mutation` ec5e8fb5… (this story edits `transaction.py`).
- Item (b), RT-3: `_offline_profile_registry` copies `mutating` from `tool_specs()`; `document_open`/`document_close` list `readOnlyHint: false`.

## Quality bar

| Q | Result | Evidence |
| --- | --- | --- |
| Q1 phases only in a collector; envelope unchanged; negligible cost | PASS | infc `test_phase_clock` (5 keys inside `collect`; envelope JSON and audit-line bytes identical with/without a collector, pinned handle and timestamp; no rollback `fingerprint_after`); external `test_phase_clock.py` (raising `perf_counter` proves no timing without a sink; < 50 µs/phase) |
| Q2 fixture small, synthetic, provenance; sha check, warm-up, n, samples where g0-verdict reads | PASS | `check_provenance` rc 0; infc `OverheadReferenceFixtureTest` (1 Body, 1 Link, all valid); `fixture-changed.log` exit 2; external sha-mismatch and writer→reader tests; conda 26.3/py3.11 run of the ci.yml command: 20 samples |
| Q3 banner with n; report-only while null; pass/fail with a budget; injected slowdown fails; mismatch/missing reported | PASS | `g0-gates.log` (below); external `test_overhead_leg.py` covers every matrix row |
| Q4 ci.yml measures, uploads, downloads; valid workflow | PASS locally; CI run pending the decision-52 push | `test_ci_workflow.py` 3 passed; ci.yml commands replayed in `g0-gates.sh` |
| Q5 (a) guard only where proven; hashers; every registry entry == runner hasher | PASS | `probe-main.log`; `test_should_equal_the_registry_sha_when_any_registered_validator_is_hashed`; `g0-base.log` shows base FAIL `verify_export_step (stale)` |
| Q6 (b) readOnlyHint false for document_open/close | PASS | `test_should_publish_the_catalog_read_only_hint_when_the_offline_profile_is_listed` (red on base runner) |
| Q7 additive only; schemas; status vocab; imports | PASS | `gen_schemas --check`, `check_status_vocab`, `check_imports` rc 0; no contracts change |
| Q8 gates | PASS | below |

## Gates (head 38abb1b4)

| Gate | Result |
| --- | --- |
| `ruff check .` | All checks passed |
| `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | rc 0 each |
| External, `git archive` export, `uv run --project <repo> --no-sync`, `PYTHONPATH=<export>/src` | 15 failed, 2488 passed, 6 skipped; the 15 = `test_fcb_cua_wrapper` 13 + `test_fcb_py_wrapper` 2, the known host-environment set (`external.log`) |
| Full infc, `fcb-desktop`, rebuilt image | `Ran 1797 tests` `OK (skipped=1)` (`infc-full.log`) |
| Sweeps, rebuilt image | `run_mcp_e2e` 29/29, `run_mcp_edge_cases` 14/14 |
| ci.yml stub legs | G0 `--stub` rc 1, G1 `--stub` rc 1, G3 `--stub` rc 1, `score_grader --check` rc 0 |
| ci.yml g0-verdict on CI-equivalent samples | `run G0` rc 1 with `run G0: wrote 5 reports`; `ci-check G0` rc 0 |

`ci-check G0` at head, conda samples:

```
  Bridge overhead: median 8.8 ms/mutation, n=20 (report-only: budget not fixed; host ci.yml/headless; fixture reference.FCStd)
    gate fingerprint 1.0 ms | snapshot 3.3 ms | fingerprint after 2.8 ms | post-verify 1.4 ms | recompute (not counted) 0.5 ms
gate G0 ci-check: PASS
```

Slowdown proof, temporary `budget_ms: 20` in an export copy only (samples measured with `fcb-py` in `fcb-desktop`, `local/`):

```
local-normal: median 6.7 ms/mutation, n=20 (budget 20.0 ms ...)            -> ci-check PASS rc 0
local-slow:   median 76.9 ms/mutation, n=20 (budget 20.0 ms; injected slowdown 50.0 ms ...)
  FAILURE leg-e: bridge overhead median 76.9 ms/mutation > budget 20.0 ms (n=20) -> rc 1
no samples, fixed budget: FAILURE leg-e: bridge overhead evidence missing      -> rc 1
no samples, null budget:  "no samples ... (report-only: budget not fixed)"     -> rc 0
```

`__main__` proof, `fcb-py` in `fcb-desktop` (`probe-main.log`):

| Script | Base 53b7efe0 | Head |
| --- | --- | --- |
| `score_export_verify.py` | rc 1 `NameError: name 'stats'` | rc 0, 3 verifiers scored |
| `score_verify_shape.py` | rc 1 `NameError: name 'verify'` | rc 0, 11/11 |
| `collect_evidence_infc.py` | rc 1 `NameError: name 'Path'` | rc 0, G0.3 + G0.5 written |
| `score_g2_infc.py` | rc 1 `NameError: name 're'` | rc 1 = "BARS NOT MET" (pre-existing: `fingerprint`, `run_mutation`, `verify_sketch` have no driveable planted case); no NameError |
| `score_render_tone.py` | rc 0 | rc 0 (not guarded) |

FreeCADCmd loads a script under its file stem (`Application.cpp:3147`), so the failure and the guard concern the plain FreeCAD-Python `__main__` run.

## Review

Three fresh lenses (Blind Hunter opus/high, Edge Case Hunter opus/high, Verification Gap sonnet/medium); 23 triage rows in the spec. Patched: main_guard test now proves the flag is set by the guard (red with the line removed); budget parser rejects unknown/repeated keys and non-UTF-8; banner takes the fixture from the samples; writer→reader success-path test and infc fixture-content test; falsifiable no-collector test; docstrings. The first CI patch (`continue-on-error`) broke `test_ci_workflow` and was replaced by ordering (38abb1b4). Deferred (deferred-work.md): phase-placement test with a slow recompute; design-doc drift of §3.2/§3.3 (ContextVar collector, separate CI step, banner printed not stored in `ReportBanner`).

## Smell check

- Duplicated Code: each guarded script carries a 3-line `main_guard` call and its own `_RUN_FLAG`; accepted (the logic lives in one helper; the flags were already per script). `ci_check_command` and `compute_verdict` each call `overhead.evaluate` and append `leg-e` (5 lines); accepted, `ci-check` is a declared subset of `verdict`.
- Speculative Generality: `_OVERHEAD_GATES = frozenset({"G0"})` names the one gate whose run carries samples; accepted (design §3.3 ties the leg to the headless G0 run).
- Long Parameter List: `compute_verdict` gains one optional parameter; accepted.
- Shotgun Surgery, Feature Envy, Data Clumps (`Budget` is a dataclass), Long Method, Divergent Change, Large Class, Primitive Obsession, Message Chains, Dead Code: none found in the diff.

## Open for the leader / user

- `budget_ms` stays null until the decision-52 push; then the median four-phase sum of the CI samples × 1.5, rounded up to 10 ms, in a one-file commit.
- Small numbers: the fixture overhead is about 7–9 ms locally, so the budget will be about 15–20 ms. Shared-runner jitter at that scale can make leg e flaky, and cost that grows with document size shows weakly on a small fixture. Weigh both when fixing the budget.
- `overhead-reference.yaml` says `license_checked: {by: claude-agent (not the operator)}`; every other manifest is signed by TanNT. The user confirms or re-signs.
- Re-scoring rewrote run ids and dates on registry blocks whose sha did not change.
- Any later edit to a hashed source stales the registry; the pinned test then fails until the scorer is re-run in the container.
- Not verified: the new ci.yml steps on GitHub Actions (only the conda 26.3/py3.11 throwaway container, amd64 under Rosetta); the G3 replay step was not re-run (its sources and registry entry are unchanged).

## Round 2: red team (redteam-14-10.md) and verifier (verify-14-10.md D1)

Commits 8ef9bf66 + 9336f537 (RT-1), 7462effa (RT-3), 3e430fef (RT-2), 2d81fd7f (D1, host label). No change under `src/`, so the image, the full infc run and the sweeps of round 1 still hold.

| Item | Fix | Red before / green after |
| --- | --- | --- |
| RT-1 medium: samples with no `host`/`op`/`fixture_sha256` passed a fixed budget | `_read_samples` rejects a basis field that is missing, null, empty or not a string: with a fixed budget the leg FAILs as missing evidence; with a null budget it reports. A real host or fixture-hash mismatch stays report-only (§3.3 says so). §3.3 is silent on op, so another op FAILs a fixed budget (strict reading) | 14 new test cases red on 42b8f25f, green after |
| RT-2 medium: `derive_verdict` (`contracts/report.py`) not hashed for the export and shape verifiers | `contracts/report.py` added to `score_export_verify.VALIDATOR_SOURCES`, `score_verify_shape.VALIDATOR_SOURCES` and the runner sets; re-scored in `fcb-desktop` through the real scorers as `__main__` (`rescore-rt2.log`): export 3 × sensitivity 1.0 / false alarm 0.0, shape 11/11; new shas export f1223426…, shape a416eda7… | new source test 4 red, green after; mutant `derive_verdict` → always `"OK"` (`rt2-mutant.log`): registry pin passes at 7462effa (mutant survives), fails at 3e430fef (mutant killed) |
| RT-3 low: `ci-check G0` checked only cited validators | `ci-check` also fails, naming the entry, when any uncited registry entry does not match its source hash | new test red, green after |
| D1 low: a guarded script without its guard exits 0 silently | static test: each of the six guarded scripts calls `main_guard.rerun_outside_main(__name__, __file__, <FREECAD_BUDDY_* flag>)` before its first FreeCAD-side import | mutant with the guard removed from `score_verify_shape.py` fails the test (`d1-mutant.log`) |
| Host label (verifier note) | the CI host is the literal `--host ci.yml/headless` in the ci.yml step; a test requires it to equal `budget.yaml` `host` | mutant `--host ci-headless` fails the test (`host-mutant.log`) |
| RT-4 low (collector leaks into an asyncio task; nested collector hides inner phases) | no change: no product code calls `collect()`; only `measure_overhead.py` and tests do | n/a |

Gates at 2d81fd7f: ruff clean; 5 script checks rc 0; external export 15 failed / 2515 passed / 6 skipped (the 15 = cua_wrapper 13 + py_wrapper 2, `external-r2.log`); ci.yml g0 replay (`g0-gates-r2.log`): stub legs rc 1, `run G0` wrote 5 reports, `ci-check G0` PASS with the report-only banner; temporary 20 ms budget: 6.7 ms PASS, injected 76.9 ms FAIL, no samples FAIL.
