# Story 14.10: red team

Target: diff `de7ce355...42b8f25f`. Work copy: `git archive 42b8f25f` export in the scratchpad (removed after the run). Host pytest: `uv run --project <repo> --no-sync`, `PYTHONPATH=<export>/src`. No FreeCAD, no container, no Docker on the host.

Baseline in the export: `test_overhead_leg.py`, `test_phase_clock.py`, `test_main_guard.py`, `test_g0_ci_check.py`, `test_harness_g1.py`, `test_ci_workflow.py`: `92 passed`.

Probe scripts were in a separate scratchpad directory and ran with `python -I`, with the export put on `sys.path`.

## Reproduced

### RT-1: medium, Q3. Samples with no basis fields pass leg (e) when the budget is fixed

- `benchmarks/harness/overhead.py:157-162` `_basis_mismatch` compares `data.get(key)` with the budget. A missing key gives `None`, which counts as a "mismatch".
- `benchmarks/harness/overhead.py:202-203` `if not fixed or mismatch: return LegOutcome(banner, None)`. So a mismatch always passes the leg.
- The docstring at `overhead.py:168` says: "Missing or malformed samples fail the leg when the budget is fixed." A samples document with no `host`, `op` or `fixture_sha256` is malformed. It is not a document "from another basis". But `_read_samples` (`overhead.py:132-150`) checks only `schema` and the phase durations.
- Design §3.3 and the spec matrix make a real mismatch report-only ("samples host or fixture sha ≠ budget.yaml"). They say nothing that lets a missing basis pass.
- Reproduction: `budget_ms` 20.0 with the committed basis, 20 samples at 100 ms per phase (400 ms per mutation):

```
control: full basis, slow       -> failure='bridge overhead median 400.0 ms/mutation > budget 20.0 ms (n=20)'
no host/op/fixture_sha256 keys  -> failure=None
     Bridge overhead: median 400.0 ms/mutation, n=20 (report-only: basis mismatch (host None != 'ci.yml/headless'; fixture_sha256 None != '48322c92...
host null                       -> failure=None
host trailing space             -> failure=None
```

- Why medium and not high: the only writer, `measure_overhead.py:155-166`, always writes all three fields. To reach this case, a person must hand-write the file, or a future writer must drop a field.
- Fix: in `_read_samples`, reject a document where `host`, `op` or `fixture_sha256` is not a non-empty string. It then fails as "evidence missing" while the budget is fixed. Add one row to `test_overhead_leg.py`. Do this before the leader fixes `budget_ms`.

### RT-2: medium (not introduced by this diff), Q5. The export and shape hashers do not cover `contracts/report.py`, and the verifier verdict comes from that file

- `src/freecad_buddy/adapters/export_verdict.py:96` `report["verdict"] = derive_verdict(report)`. Also `usecases/exports.py:881` and `usecases/verify.py:103`.
- `derive_verdict` is in `src/freecad_buddy/contracts/report.py`. `runner._EXPORT_VERIFIER_SOURCES` (`benchmarks/runner.py:107-112`) and the `verify_shape` set do not hash that file. The scorer `score_export_verify.py:124` counts a fault as detected only on a "non-OK verdict".
- Reproduction: in a second export copy, edit `contracts/report.py` so that `derive_verdict` always returns `"OK"`. Every planted export fault then reads OK. Run the pinned registry test:

```
grep: 98:    return "OK"  # rt probe: every failed export check now reads OK
pytest tests/external/test_g0_ci_check.py -k registry_sha -> 1 passed, 14 deselected
```

- Result: `verify_export_step`, `verify_export_stl`, `verify_export_3mf` and `verify_shape` stay "current". Leg (b) and `ci-check G0` pass over a verifier whose behavior changed.
- This gap existed before this story (the scorer's `VALIDATOR_SOURCES` defines the set). The story copied the same set into the two new stl/3mf hashers. To fix it, change the scorer and the runner together and re-score in the container. Route: 14.10b or deferred-work.

### RT-3: low, Q5. `ci-check G0` does not fail on a stale stl, 3mf or render-tone hash

- `benchmarks/harness/verdict.py:118-122` checks only the validators that the gate's criteria cite. `benchmarks/g0/gate.yaml` cites only `verify_shape` (line 30) and `verify_export_step` (line 38).
- Reproduction: append one comment line to `usecases/render_tone.py` in an export copy.

```
test_should_equal_the_registry_sha_when_any_registered_validator_is_hashed -> FAILED
  {'verify_render_tone': ('016f1204...', '8cf143ba...')}
ci-check G0 leg-b failures with render_tone edited: []
```

- So the answer to "does `ci-check` fail on a stale hash for EVERY entry" is no. Only the pinned external test fails, and it runs in the CI `External suite` step. CI is still red, so this is low. The stl and 3mf hashes use the same files as `verify_export_step`, so `ci-check` catches them through that entry. `verify_render_tone` is caught only by the pytest.

### RT-4: low, Q1. A collector can leak into an asyncio task, and a nested collector hides inner phases

- `src/freecad_buddy/usecases/phase_clock.py:33-42`. A task created inside `collect()` copies the context. It keeps writing to the old sink after the block ends. A nested `collect()` keeps the inner phases out of the outer sink.

```
thread sees sink: False
outer ['a'] inner ['b']
stale sink after collect exit: {'late': 0.00024994369596242905}
no-sink phase cost: 0.32 us
```

- Product code cannot reach this: `grep` finds no `collect()` caller in `src/`. Only `measure_overhead.py` and the tests use it. Threads (the marshal and the pump) start with an empty context and record nothing. The phase cost with no sink is 0.32 µs.

## Checked, no defect found

| Q | Attack | Result |
| --- | --- | --- |
| Q3 | fixed budget, n=5 or n=21 | fails: `n=5 differs from the budget's n=20` |
| Q3 | `NaN`, `-1.0`, `Infinity`, `true` as a phase value; an empty file | each fails as "evidence missing" |
| Q3 | samples with `inject_slowdown_ms` | the banner shows it; the leg judges only the median. In `src/`, `grep slowdown` finds nothing. The CI command passes no inject flag |
| Q2 | phase placement for `sketch_create` | no `recompute()` inside `post_verify`, `_written_references` or `fingerprint`; sketch_create has no `recompute_check` |
| Q5 | `main_guard` exit codes | `sys.exit(main())` that returns 3: rc 3, printed once. Raise: rc 1 with a traceback. Plain return: rc 0. No double run |
| Q5 | shared flag `FREECAD_BUDDY_RUN_FAULT_SCORER` (`score_verify_shape`, `score_g2_infc`) | neither file imports the other. Both import only `score_export_verify`, which has its own flag. Nothing starts by accident |
| Q4 | ci.yml order | no `continue-on-error`. Measurement and upload come after the G3 upload (`if: always()`). A failure in an earlier step skips the measurement but still fails the job. The measurement cannot hide a red test step |
| Q4 | upload `if-no-files-found` | the default `warn` (Context7, actions/upload-artifact) is safe here: `measure_overhead.py` exits non-zero unless it wrote `samples.json` |
| Q6 | offline registry hints | all 16 `READ_ONLY_PROFILE` tools: `mutating` equals `tool_specs()`. `readOnlyHint` is the only hint (`mcp_server.py:113`). `MethodRegistry.dispatch` does no audit, so `mutating=True` on `document_open`/`close` changes no actor result |

## Not reproduced

- low, Q4: the `g0-verdict` download of a missing `g0-overhead-26.3` artifact. I expect `actions/download-artifact@v4` to fail the step, but I did not run GitHub Actions. Test to add: the first CI run after the push, with the measurement step temporarily forced to skip.
- low, Q5: the guard under FreeCAD 1.1.4 `FreeCADCmd` and 26.3. This needs FreeCAD (container only). The builder's `probe-main.log` covers 26.3 `fcb-py`.
- low, Q1: `tests/infc/test_phase_clock.py` `test_should_leave_no_collector_behind_when_a_mutation_runs_outside_one` asserts `_SINK.get() is None`. Only `collect()` sets `_SINK`, so this test cannot fail. The external raising-`perf_counter` test is the real proof. Test to add (infc): patch `phase_clock.time.perf_counter` to raise, then run `sketch_create` outside a collector and expect `OK`.
- low, Q1: a timed-out H1 call (decision 41) while a collector is active. No product path makes a collector, so this is not reachable. Test to add only if a collector ever moves into the bridge.

## Verdict

**PASS.** No high finding reproduced. RT-1 is new code: fix it before `budget_ms` is fixed. RT-2 existed before this story and needs a scorer and registry change. RT-3 and RT-4 are low.
