---
title: '14.10 Bridge overhead budget leg in the harness'
type: 'feature'
created: '2026-12-11'
status: 'done'
baseline_commit: '53b7efe0275b052120df28d28a9c47a7635b2ed5'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/validation-harness-design.md'
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-decisions.md'
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-status.md'
  - '{project-root}/_bmad-output/implementation-artifacts/quality-bar-14-10.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Bridge overhead per mutation (gate fingerprint, snapshot, fingerprint after, post-verify) can grow back unnoticed: no harness measures it, and no gate leg fails on it (CAP-8, AD-24). The G0 CI check is also not trustworthy today: `verify_export_step` is stale at base (`runner._validator_src_hasher` 11e78454… vs registry 42eacb77…, staled by 14.7b `exports.py` edits), three registry entries have no runner hasher, and in-FreeCAD scorers die as `__main__` on 26.3.

**Approach:** Opt-in per-phase clock in the mutation path; a committed synthetic reference fixture (one `App::Link`, one Body); a headless measurement (1 warm-up + n `sketch_create`) that the CI `headless` job runs and uploads; `budget.yaml`; budget leg (e) in `verdict` and `ci-check G0` with the banner line; report-only while `budget_ms` is null or the basis differs. Make every registry hash equal the runner hasher. Fix RT-3.

## Boundaries & Constraints

**Always:** Production envelopes unchanged (clock records only inside an explicit collector). `recompute()` and the op body never count against the budget. Fixture, host and budget change together. Hooks stay stdlib in `usecases/` (AD-12). FreeCAD runs only in `fcb-desktop` or a throwaway conda container, never on the host. Registry hashes come from re-running scorers, never hand edits.

**Never:** New status member (AD-17); a non-additive schema change (AD-28); an FCStd copy of the reference document in git; slowdown injection in product code (harness only); a sampler/profiler.

**Decisions (decision 52, team-lead 2026-12-11):**
- Scope: CAP-8 core + (a) scorer `__main__` guard, missing hashers and stale `verify_export_step` + (b) RT-3. Items (c) seat_plug failure path, CAP-7 typed call and (d) fingerprint-cache drift go to new Story 14.10b.
- Budget host `ci.yml/headless`. The leg lands report-only (`budget_ms: null`); the leader fixes `budget_ms` from the first CI samples after the push = median four-phase sum × 1.5, rounded up to 10 ms.
- Guard only files proven to fail as `__main__` in the container. Re-score through the real scorers; a test pins registry == runner hasher for every entry.
- Injected slowdown only in the harness; record one local run that fails with a temporary budget and passes without the injection.
- A test proves the envelope and audit lines are byte-identical with and without a collector.
- Fixture well under 1 MB, synthetic, built by a script, with provenance; no reference-document content.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Report-only | `budget_ms: null`, samples present | Banner line with per-phase medians and n; leg passes | N/A |
| Within budget | budget fixed, basis matches, median sum ≤ budget | Leg PASS, banner shows budget | N/A |
| Injected slowdown | same, `--inject-slowdown-ms` run | median sum > budget → `leg-e` FAIL, ci-check exit 1 | N/A |
| Basis mismatch | samples host or fixture sha ≠ budget.yaml | Report-only, line says basis mismatch | N/A |
| Samples missing | budget fixed, no `overhead/samples.json` | FAIL (missing evidence never passes) | message names path |
| Samples missing, budget null | no samples | Report-only "no samples" | N/A |
| Fixture changed | sha256 of fixture ≠ `fixture_sha256` | measurement refuses, exit non-zero | message |

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/usecases/confirm.py:324` `gate_mutation` -- takes the gate fingerprint (`fingerprint` import line ~353). Phase `gate_fingerprint`.
- `src/freecad_buddy/usecases/transaction.py:833` `_bracket` -- `saveCopy` (phase `snapshot`), `recompute_and_verify:440` (`document.recompute()` = `recompute`, refs + `post_verify` = `post_verify`), `fingerprint(document)` after commit = `fingerprint_after`. Only the success path is timed for the budget.
- `src/freecad_buddy/usecases/sketches.py:629` -- `sketch_create` call shape for the measurement (registry + `with_document`); `tests/infc/test_sketch_tools.py` shows a headless call.
- `benchmarks/runner.py:103` `_VALIDATOR_SOURCES`, `:276` `_validator_src_hasher`, `:668` `ci_check_command`, `:1192` offline registry (RT-3).
- `benchmarks/harness/verdict.py:249` `compute_verdict` -- legs a–d; add leg e.
- `benchmarks/g0/export-fault-injection/score_export_verify.py:36,189,400`; `benchmarks/g0/render-fault-injection/score_render_tone.py:41,79,210`; `benchmarks/g0/fault-injection/score_verify_shape.py:51,350` -- hash sources and the `__main__` guards.
- `docs/references/FreeCAD/src/App/FreeCADInit.py:740` -- `Transient.cleanup` deletes module globals of `__main__`.
- `.github/workflows/ci.yml` `headless` + `g0-verdict` -- add measure+upload, download.
- `scripts/check_provenance.py` -- fixture needs `_registry/provenance/overhead-reference.yaml`.
- Do not change: `tests/close-loop/check_harness.py`, `docs/references/FreeCAD`, `CLAUDE.md`.

## Tasks & Acceptance

**Execution:**
- [x] `src/freecad_buddy/usecases/phase_clock.py` (new, stdlib) -- `collect()` context manager (ContextVar sink) and `phase(name)` timer; no sink = no record -- one clock, AD-12-legal, production unchanged.
- [x] `usecases/confirm.py`, `usecases/transaction.py` -- wrap the five phases -- design §3.3 split.
- [x] `benchmarks/overhead/build_reference.py`, `reference.FCStd`, `_registry/provenance/overhead-reference.yaml` -- small synthetic Body + `App::Link` fixture.
- [x] `benchmarks/overhead/budget.yaml`, `benchmarks/overhead/measure_overhead.py` (in-FreeCAD; sha check, warm-up, n samples, `--inject-slowdown-ms` harness-only) -- writes `gate-artifacts/g0/<run>/overhead/samples.json`.
- [x] `benchmarks/harness/overhead.py` (pure) -- medians, banner line, leg-e outcome; used by `verdict.py` (leg e) and `runner.py ci-check`.
- [x] `benchmarks/harness/main_guard.py` (new) + the in-FreeCAD scorers/collectors that fail as `__main__` on 26.3 -- re-run under a non-`__main__` name via `runpy` -- item (a).
- [x] `benchmarks/runner.py` -- `_VALIDATOR_SOURCES` for `verify_export_stl`, `verify_export_3mf`, `verify_render_tone`; RT-3 `mutating` from the catalog spec.
- [x] `benchmarks/_registry/validators.yaml` -- re-score export + render suites in the container; every entry equals the runner hasher.
- [x] `.github/workflows/ci.yml` -- headless: measure + upload `g0-overhead-26.3`; g0-verdict: download into the run dir.
- [x] Tests: infc (phases recorded only inside `collect`, success-path keys present, envelope unchanged); external (leg-e matrix rows, banner text, hasher-equals-registry for every entry, RT-3 hint, guard).

**Acceptance Criteria:**
- Given the fixture in the container, when `measure_overhead.py` runs, then `samples.json` holds n per-phase samples plus recompute, and `ci-check G0` prints the banner line with n.
- Given every registry entry, when `_validator_src_hasher(name)` runs, then it equals `validator_sha`.
- Given `freecadcmd <scorer>.py` on 26.3, when run as `__main__`, then it scores without `NameError`.

## Verification

**Commands:**
- `uv run ruff check .`; the 5 `scripts/` checks incl. `gen_schemas.py --check` -- clean.
- external pytest in a `git archive` export (`uv run --project <repo> --no-sync`, `PYTHONPATH=<export>/src`) -- only the known host-environment failures.
- full infc in `fcb-desktop`; `run_mcp_e2e.py` + `run_mcp_edge_cases.py` on the rebuilt image -- green.
- ci.yml g0 commands as CI runs them (`run G0`, `ci-check G0`) with real samples -- green; with injected slowdown and a fixed budget -- exit 1.

## Implementation Notes

- `__main__` failures proven in `fcb-desktop` with `fcb-py` (plain FreeCAD Python), `tests/uat/run/2026-12-11-s14-10-impl/probe_scorers.sh`: `score_export_verify` (`stats`), `score_verify_shape` (`verify`), `collect_evidence_infc` (`Path`), `score_g2_infc` (`re`). `score_render_tone` works and stays unguarded. FreeCADCmd loads a script under its file stem (`Application.cpp:3147`), so the guard covers the plain-Python `__main__` run, which is where the failure is.
- Re-score through the real scorers in a private container copy: export sha `11e78454…` (staled at base by 14.7b), `run_mutation` `ec5e8fb5…` (this story edits `transaction.py`), render re-run, unchanged blocks get new run ids/dates.
- Fixture `reference.FCStd` 10,457 bytes: Body (40x20x10 plate, r4 hole) + `App::Link` to it.
- Local measurement (throwaway conda 26.3/py3.11 container, Rosetta): median four-phase sum 8.8 ms, n=20. Slowdown demo with a temporary `budget_ms: 20` in an export copy: plain 6.7 ms exit 0; `--inject-slowdown-ms 50` 76.9 ms exit 1 `leg-e`.
- Added after the implementation pass: external test for the "fixture changed" matrix row (`measure_overhead.main` exit 2, nothing written).

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence / route |
|---|---|---|---|---|
| 1 | VG, Edge | `test_main_guard` sets the run flag in the child env, so removing `os.environ[run_flag]="1"` still passes | medium | `_run()` builds `env = {**os.environ, "FCB_TEST_RUN_FLAG": "1"}` for both cases; patch |
| 2 | VG | `--inject-slowdown-ms` hook has no automated test | low | Rejected: harness-only proof tool; recorded container run shows 6.7 → 76.9 ms; a test needs FreeCAD |
| 3 | VG | phase placement checked by name only (recompute could move into `post_verify`) | low | Deferred (deferred-work): a slow-recompute infc test needs a patched `Document.recompute` (C method); matters once `budget_ms` is fixed |
| 4 | Blind | basis mismatch turns a fixed budget report-only; `--host` is free text | false | Mandated by validation-harness-design §3.3 ("reports and does not fail when … samples come from a host or a fixture hash other than the fixed ones"); ci.yml passes the same literal label |
| 5 | Blind, Edge | basis omits FreeCAD version | low | Rejected: §3.3 defines the basis as number, fixture, host; ci.yml pins `freecad=26.3`, so a version change is a host change that re-fixes all three |
| 6 | Blind | samples not tied to run id / not bound by human tokens | low | Rejected: samples live in the run dir; G0 tokens bind reports per §7; no reachable swap in CI |
| 7 | Blind | design drift: §3.3 says `run_mutation` returns durations and the runner measures after Spin bridge; banner goes into each `ValidationReport` | medium | Deferred as doc/contract correction for the leader at epic close: ContextVar collector + gate fingerprint in `confirm`, separate CI step; `ReportBanner` has no budget field (adding it is a contracts + schema change) |
| 8 | Blind | samples not independent (document grows per sketch); no spread shown | low | Rejected: same fixed procedure and n on every run, so medians compare; spread is for the leader's budget fix from CI samples |
| 9 | Blind, Edge | `parse_budget` accepts unknown and duplicate keys | low | Kept: the leader edits `budget.yaml` next (decision 52); a typo would leave the leg report-only; patch |
| 10 | Edge | `#` inside a quoted value is cut | low | Rejected: no budget value carries `#`; fix needs a quote-aware parser |
| 11 | Blind, Edge | `measure_overhead` failure paths (`--n 0`, failed open, missing fixture, temp dir leak, NaN slowdown) end in a traceback | low | Rejected: CI never passes `--n`/inject; every path fails loudly; empty samples read as "no sample" |
| 12 | Edge | `load_budget` lets `UnicodeDecodeError` escape | low | Kept: direct correction; patch |
| 13 | Blind | no test that `main` writes samples `evaluate` accepts; no test the fixture holds Body + Link | medium | Patch: success-path external test + infc fixture test |
| 14 | Blind | `run_mutation` source set lacks `phase_clock.py` (and `confirm.py`) | low | Rejected: `phase` re-raises in `finally` and changes no control flow; widening the set means a scorer + registry change outside this story |
| 15 | Blind, Edge | `fp_before=None` path untimed; inject docstring overclaims | low | Timing: false for the measured op (sketch_create always passes the gate record). Docstring: patch |
| 16 | Blind | no-collector test cannot fail | low | Kept (direct test fix): patch with a raising `perf_counter` |
| 17 | Blind, Edge | measurement crash blocks CI while "report-only" and skips the G3 step | medium | Patched first with `continue-on-error`; that broke `test_ci_workflow` (ci.yml bans `continue-on-error`, every step blocks). Final fix 38abb1b4: the measurement runs last in `headless`, after the G3 replay and its `if: always()` upload, so a failed measurement fails the job (missing evidence is loud) without skipping other legs |
| 18 | Blind | provenance `license_checked` by agent | low | Not code: for the user to confirm (reported) |
| 19 | Blind | `build_reference` docstring "Deterministic" vs non-reproducible bytes | low | Patch (wording) |
| 20 | Blind | banner fixture from budget, host from samples | low | Patch (direct correction) |
| 21 | Blind, VG | `main_guard` leaves the flag in env; exits 0 when the script returns | low | Flag leak rejected (no scorer spawns a child that imports another scorer); docstring patch |
| 22 | Blind | unrelated fixes mixed into the diff | false | Items (a) and (b) are in scope (decision 52); commits are split per item |
| 23 | Edge | AC says `freecadcmd` but guard only covers plain-Python `__main__` | low | Rejected (fix edits the spec AC); Implementation Notes record what the guard covers |
| 24 | Red team RT-1 | samples with no basis fields pass a fixed budget | medium | Fixed 8ef9bf66: missing/malformed basis fails; real host/fixture mismatch reports (§3.3); other op fails |
| 25 | Red team RT-2 | `derive_verdict` not in the export/shape hashed sources | medium | Fixed 3e430fef + container re-score; mutant killed |
| 26 | Red team RT-3 | `ci-check` checks only cited registry entries | low | Fixed 7462effa |
| 27 | Red team RT-4 | collector leaks into asyncio tasks; nested collectors | low | Rejected: no product caller of `collect()` |
| 28 | Verifier D1 | guarded script without its guard exits 0 silently | low | Fixed 2d81fd7f: static guard test, mutant fails it |
