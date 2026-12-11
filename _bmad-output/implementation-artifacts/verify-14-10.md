# Verify 14.10: bridge overhead budget leg (CAP-8, AD-24) + items (a), (b)

Verifier: independent, claude-opus-5-5, effort medium. Branch `feat/gui-responsiveness-14-10`, head `42b8f25f3fcf5639ac3d62e27d2a07bab4b11068`, base `de7ce355`. Contract: spine AD-24; validation-harness-design §3.3; project-structure §5.1; decision 52. Quality bar `quality-bar-14-10.md`.

All runs use a `git archive 42b8f25f` export. No product code edited, no commit. Scratch logs: `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy/2767901c-9dd2-4a2e-934f-43b4bf5a9327/scratchpad/` (not kept in the repo).

## Image

The installed addon `/home/cua/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy/freecad_buddy` equals `src/freecad_buddy` at 42b8f25f: 83 `.py` files, per-file sha256 identical. No rebuild needed.

Container disk: `overlay 112G, 780M free` at start (Docker Desktop VM disk). The export copied into the container excludes `tests/uat/run` and `docs/references`. Private container path `/tmp/fcb-verify-1410`, removed at the end.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| ruff | `uv run --project <repo> --no-sync ruff check .` (export) | `All checks passed!` |
| check_imports | `python scripts/check_imports.py` | rc 0 `check_imports OK` |
| check_status_vocab | `python scripts/check_status_vocab.py` | rc 0 `check_status_vocab OK` |
| check_provenance | `python scripts/check_provenance.py` | rc 0 `check_provenance OK` |
| check_skill_shape | `python scripts/check_skill_shape.py` | rc 0 |
| gen_schemas | `python scripts/gen_schemas.py --check` | rc 0 `gen_schemas --check OK` |
| External | `PYTHONPATH=<export>/src uv run --project <repo> --no-sync pytest tests/external -q` | `15 failed, 2488 passed, 6 skipped`; the 15 = `test_fcb_cua_wrapper` 13 + `test_fcb_py_wrapper` 2 (known host set, same as builder) |
| Full infc | `fcb-desktop`, `freecadcmd /tmp/fcb-verify-1410/tree/tests/run_tests.py` | `Ran 1797 tests in 166.047s` `OK (skipped=1)`; the 5 `test_phase_clock` tests ok |
| Sweep e2e | `scripts/automation/run_mcp_e2e.py` (host uv, H1 in container) | rc 0, `29/29 checks passed` |
| Sweep edge | `scripts/automation/run_mcp_edge_cases.py` | rc 0, `14/14 edge checks passed` |
| arch-checks stub legs | `runner.py --gate G0 --stub` / `G1 --stub` / `G3 --stub`; `score_grader.py --check`; `pytest tests/external/test_assistant_readonly_profile.py` | rc 1 / 1 / 1; rc 0; `8 passed` |
| g0-verdict (ci.yml) | `emit_ci_evidence.py --run ci-42b8f25f --leg 26.3 --green true --tests 30`, samples copied to `overhead/`, `runner.py run G0`, `runner.py ci-check G0` | `run G0` rc 1 `run G0: wrote 5 reports`; `ci-check` rc 0, banner `report-only: budget not fixed`, `gate G0 ci-check: PASS` |
| Registry == runner hasher | `runner._validator_src_hasher(name)` vs `validator_sha` for every entry | 12 entries, 0 mismatched |
| Registry after container re-score | `score_export_verify.py`, `score_verify_shape.py`, `score_g2_infc.py` as `__main__` at head in the container; compare the written `validators.yaml` with the committed one | all 12 `validator_sha` equal; every `validator_sha`/`sensitivity`/`false_alarm` line identical |
| ci.yml tests | `pytest tests/external/test_ci_workflow.py tests/external/test_main_guard.py` | `6 passed` |

g0-verdict banner (builder's committed conda 26.3/py3.11 samples):

```
  Bridge overhead: median 8.8 ms/mutation, n=20 (report-only: budget not fixed; host ci.yml/headless; fixture reference.FCStd)
    gate fingerprint 1.0 ms | snapshot 3.3 ms | fingerprint after 2.8 ms | post-verify 1.4 ms | recompute (not counted) 0.5 ms
gate G0 ci-check: PASS
```

## Falsification

Each mutant was applied in an export copy, run, and reverted. A clean re-run after each set was green.

| # | Mutant | Where | Red result |
| --- | --- | --- | --- |
| F1a | `phase()` records into a global dict when no collector is active | host | `test_phase_clock.py::test_should_not_read_the_clock_and_yield_nothing_when_no_collector_is_active` FAILED |
| F1b | success envelope `text` gains `" "` while a collector is active (`transaction.py` success return) | container infc | `test_should_keep_envelope_and_audit_lines_byte_identical_when_a_collector_is_active` FAILED |
| F1c | `AuditSink._record` adds `"timed": true` while a collector is active | container infc | same test FAILED |
| F2 | `evaluate` returns no failure when samples are missing or malformed and the budget is fixed | host | 8 failed: 6 `..._samples_are_malformed[*]`, `test_should_exit_1_when_ci_check_has_a_fixed_budget_and_no_samples`, the missing-path test |
| F3 | `_BASIS_FIELDS` loses `fixture_sha256` | host | `test_should_report_only_when_the_samples_come_from_another_basis[fixture_sha256-000…]` FAILED |
| F4 | over-budget check skipped when `inject_slowdown_ms` is set | host | `test_should_fail_naming_the_median_when_an_injected_slowdown_exceeds_the_budget`, `test_should_exit_1_with_a_leg_e_failure_when_ci_check_meets_an_injected_slowdown` FAILED |
| F5 | registry `validator_sha` edited by hand: `verify_export_step` (cited by G0) | host | `ci-check` rc 1 `FAILURE verify_export_step (stale: source hash mismatch)`; `test_should_equal_the_registry_sha_when_any_registered_validator_is_hashed` FAILED |
| F5 | same, `verify_shape` (cited) | host | `ci-check` rc 1 `FAILURE verify_shape (stale: source hash mismatch)` |
| F5 | same, `verify_export_stl` / `spec_assertions` (not cited by G0) | host | `ci-check` **PASS**; only the pinned external test FAILED (see note N2) |
| F6 | `main_guard.rerun_outside_main(...)` line removed from `score_verify_shape.py` | container `fcb-py` | **Not red**: rc 0, 0 bytes of output, no scoring. See D1 |
| F7 | offline registry `mutating` false for `document_open` | host | `test_should_publish_the_catalog_read_only_hint_when_the_offline_profile_is_listed` FAILED |

## `__main__` probe (container, `fcb-py`, FreeCAD 26.3)

| Script | Base de7ce355 | Head 42b8f25f |
| --- | --- | --- |
| `score_export_verify.py` | rc 1 `NameError: name 'stats' is not defined` | rc 0; stl/3mf/step sensitivity 1.000, false_alarm 0.000 |
| `score_verify_shape.py` | rc 1 `NameError: name 'verify' is not defined` | rc 0; `planted=11 detected=11 sensitivity=1.000` |
| `collect_evidence_infc.py --run probe` | rc 1 `NameError: name 'Path' is not defined` | rc 0; `wrote G0.3 + G0.5` |
| `score_g2_infc.py` | rc 1 `NameError: name 're' is not defined` | rc 1 = bars not met (`fingerprint` planted=0 …), pre-existing as the builder recorded; no NameError |

## Overhead numbers (live, container)

Command as ci.yml, with `fcb-py` in place of the conda Python: `fcb-py benchmarks/overhead/measure_overhead.py --run <r> --host ci.yml/headless`. Each run is rc 0 and `wrote 20 samples`. FreeCAD 26.3.0, fixture sha `48322c9255e0…`. Host: amd64 container under Rosetta on an arm64 Mac, with the idle GUI FreeCAD running. This is not the CI host.

| Run | n | Median 4-phase sum | Min / max sample | gate fp | snapshot | fp after | post-verify | recompute (not counted) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v1 | 20 | 8.3 ms | 5.9 / 12.4 | 0.9 | 2.9 | 2.6 | 1.3 | 0.4 |
| v2 | 20 | 7.6 ms | 6.0 / 12.4 | 0.9 | 2.8 | 2.4 | 1.4 | 0.4 |
| v3 | 20 | 7.3 ms | 5.5 / 9.1 | 0.9 | 2.6 | 2.3 | 1.3 | 0.4 |
| vslow (`--inject-slowdown-ms 50`) | 20 | 72.9 ms | 56.9 / 78.4 | 2.5 | 6.5 | 59.2 | 3.3 | 0.9 |

Noise: the 3 medians are 7.3, 7.6 and 8.3 ms, a spread of 1.0 ms (about 13 % of the median). Single samples go from 5.5 to 12.4 ms. In the slow run, the other phases also grow by about 2× (2.5 vs 0.9 ms for the gate fingerprint). The sleep adds only to the after-fingerprint, so this growth is a side effect on the host (cache, CPU scheduling under Rosetta), not a timing error.

Temporary `budget_ms: 20` in the export copy only. It was reverted after the run, and `grep` then shows `budget_ms: null`:

```
v1:     median 8.3 ms/mutation, n=20 (budget 20.0 ms; ...)                       -> gate G0 ci-check: PASS  rc 0
vslow:  median 72.9 ms/mutation, n=20 (budget 20.0 ms; injected slowdown 50.0 ms; ...)
        FAILURE leg-e: bridge overhead median 72.9 ms/mutation > budget 20.0 ms (n=20)  -> FAIL rc 1
no samples:  FAILURE leg-e: bridge overhead evidence missing: no samples at .../overhead/samples.json -> FAIL rc 1
basis mismatch (vslow samples, fixture_sha256 changed): "report-only: basis mismatch (fixture_sha256 '0000…' != '4832…')" -> PASS rc 0
```

Fixture changed by one byte in the container copy: `measure_overhead` rc 2, `sha256 4770… != budget.yaml fixture_sha256 4832…`, and 0 samples are written.

## Q map

| Q | Result | Evidence |
| --- | --- | --- |
| Q1 phases only in a collector; envelope and audit unchanged; negligible cost | PASS | infc 5/5; F1a, F1b, F1c red; external cost test in the suite |
| Q2 fixture, provenance, sha check, warm-up + n, samples where g0-verdict reads | PASS | `check_provenance` rc 0; live rc 2 on a changed fixture; 4 live runs of 20 samples each, read by `ci-check` |
| Q3 banner with n; report-only while null; pass/fail with a budget; injected slowdown fails; mismatch/missing reported | PASS | live table above; F2, F3, F4 red |
| Q4 ci.yml measures, uploads, downloads; valid workflow | PASS locally | `test_ci_workflow` passed; diff reviewed (measurement last in `headless`, `g0-overhead-26.3` upload/download). Not verified on GitHub Actions |
| Q5 guard where proven; hashers; registry == hasher after re-score | PASS, with D1 | probe table; 12/12 equal; re-scored registry identical; F5 red for cited validators |
| Q6 `document_open`/`document_close` `readOnlyHint: false` | PASS | F7 red |
| Q7 additive, schemas, vocab, imports | PASS | `gen_schemas --check`, `check_status_vocab`, `check_imports` rc 0 |
| Q8 gates | PASS | Gates table |

## Defects

- **D1 (low): removing the `__main__` guard fails silently.** In `score_verify_shape.py` with the line `main_guard.rerun_outside_main(__name__, __file__, _RUN_FLAG)` deleted, `fcb-py score_verify_shape.py` exits rc 0, prints nothing, and scores nothing. At head, `_run_requested()` returns `_run_requested_in(os.environ)` only (the `__name__ == "__main__"` term was removed). A plain `__main__` run without the guard therefore does nothing and reports success. No test catches the guard's removal: `test_main_guard.py` covers only synthetic scripts. The same pattern is in `score_export_verify.py` and `collect_evidence_infc.py`. Impact: a scorer re-run after a future edit can "succeed" without updating the registry. The pinned registry test still catches a stale sha later. Fix options: (1) an external test that asserts each guarded script calls `main_guard.rerun_outside_main` before `import FreeCAD`; or (2) make `_run_requested()` fail loudly (exit non-zero) when `__name__ == "__main__"` is reached.

## Notes (not defects)

- **N1:** a basis mismatch with a fixed budget passes as report-only: a 72.9 ms median against a 20 ms budget gives rc 0, and only the banner says so. This is mandated by validation-harness-design §3.3 and triaged in spec row 4. Risk: `--host` is free text in ci.yml, so a typo in the label would turn the leg report-only for good while the gate stays green. The leader should weigh this when the budget is fixed.
- **N2:** `ci-check G0` checks only the validators that G0 cites (`verify_shape`, `verify_export_step`). A hand edit of any other registry entry is caught only by the pinned external test `test_should_equal_the_registry_sha_when_any_registered_validator_is_hashed`, which also runs in CI.
- **N3:** a budget from decision 52 would be about 8.8 × 1.5 → 20 ms. Local samples reach 12.4 ms, which is still under 20 ms. Shared-runner jitter has not been measured. The CI samples will decide.

## Not verified

- The new ci.yml steps on GitHub Actions (no push).
- The conda 26.3/py3.11 measurement (the builder's samples were used for the CI-equivalent g0-verdict; my live runs used `fcb-py`).

## Verdict

**PASS with one low defect (D1).** Every gate is green. Every requested falsification turns a test or gate red, except F6 (D1): with the guard removed, the scorer does not die, it exits 0 silently. The base scorers die as `__main__` and the head scorers run.

End state: `fcb-desktop` up, FreeCAD pid 10788, healthz OK, `document_list` → 0 open documents; `/tmp/fcb-verify-1410` removed; none of my processes are running.

## Round 2 re-check (head 1eec59ae)

Scope: RT-1, RT-2 (re-score), RT-3, D1 and the host-label pin (commits 8ef9bf66, 9336f537, 7462effa, 3e430fef, 2d81fd7f). `git diff 42b8f25f 1eec59ae -- src` is empty (0 lines), so infc, the sweeps and the image rebuild were skipped by the lead's instruction. All runs use a `git archive 1eec59ae` export.

### Gates

| Gate | Result |
| --- | --- |
| ruff | `All checks passed!` |
| `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | rc 0 each |
| External, export | `15 failed, 2515 passed, 6 skipped`; the 15 = `test_fcb_cua_wrapper` 13 + `test_fcb_py_wrapper` 2 (known host set) |
| Registry == runner hasher | 12 entries, 0 mismatched; `verify_export_step` f1223426…, `verify_shape` a416eda7… |
| ci.yml arch-checks | `G0 --stub` rc 1, `G1 --stub` rc 1, `G3 --stub` rc 1, `score_grader --check` rc 0, `test_assistant_readonly_profile` 8 passed |
| ci.yml g0-verdict (`emit_ci_evidence` + builder conda samples) | `run G0` rc 1 `run G0: wrote 5 reports`; `ci-check G0` rc 0, `report-only: budget not fixed`, median 8.8 ms n=20, `PASS` |

### Mutants (export copy; each reverted; clean re-run `81 passed`)

| # | Mutant | Red result |
| --- | --- | --- |
| a | TEMP `budget_ms: 20`; my v1 samples with `host` removed / `op` removed / `fixture_sha256` removed | `ci-check` rc 1 each: `FAILURE leg-e: bridge overhead evidence missing: samples at … carry no host` (also `no op`, `no fixture_sha256`) |
| a | TEMP budget 20; samples with `op: feature_pad` | `ci-check` rc 1 `FAILURE leg-e: bridge overhead samples measure op 'feature_pad', not 'sketch_create'` |
| a | code: basis-field loop removed from `_read_samples` | `test_overhead_leg.py` 13 failed (e.g. `..._bad_basis_field[int-op]`, `test_should_report_only_when_a_null_budget_meets_a_missing_basis_field`) |
| b | `derive_verdict` returns `"OK"` first (`contracts/report.py`) | `test_should_equal_the_registry_sha_when_any_registered_validator_is_hashed` FAILED; `ci-check` rc 1: `verify_shape`, `verify_export_step` stale, `verify_export_stl`, `verify_export_3mf` stale `(not cited by G0)` |
| c | hand edit of an uncited `validator_sha`: `verify_export_stl`, `spec_assertions` | `ci-check` rc 1 each: `FAILURE <name> (stale: source hash mismatch; not cited by G0)` |
| d | guard line removed from `score_verify_shape.py` / `collect_evidence_infc.py` / `measure_overhead.py` | `test_should_guard_before_any_freecad_import_when_the_script_runs_in_freecad[<script>]` FAILED each time |
| e | ci.yml `--host ci.yml/headless` → `--host ci-headless` | `test_should_measure_on_the_budget_host_label_when_ci_runs_the_overhead_step` FAILED |

### Container re-score reproducibility

`fcb-py -u benchmarks/g0/export-fault-injection/score_export_verify.py` in `fcb-desktop` on a `1eec59ae` copy: rc 0; stl and 3mf have sensitivity 1.000 and false_alarm 0.000, and step has sensitivity 1.000 and false_alarm 0.000. The `validators.yaml` that it wrote is byte-identical to the committed file (`diff` rc 0).

### Round 2 verdict

**PASS.** D1, RT-1, RT-2 and RT-3 are fixed. Every requested mutant turns a test or `ci-check` red. N1 now has a pin test on the ci.yml host label, and N2 is fixed by RT-3. Container end state: FreeCAD pid 10788, healthz OK, 0 open documents, `/tmp/fcb-verify-1410` removed.
