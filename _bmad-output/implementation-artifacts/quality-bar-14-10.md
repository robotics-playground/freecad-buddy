# Story 14.10: quality bar

Base: de7ce355. Plan: builder-14-10 plan message (2026-12-11); spec `spec-14-10-overhead-budget-leg.md`. Scope per decision 52: CAP-8 core plus items (a) and (b); items (c), (d) and the CAP-7 typed-call timing move to 14.10b.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | Per-phase timing (gate fingerprint, snapshot, recompute, post_verify, fingerprint_after) is recorded only inside a collector; outside it nothing is recorded, the result envelope is unchanged, and the cost is negligible | AD-24; AD-17 | infc + external |
| Q2 | Committed reference fixture: small, synthetic, built by a script, with a provenance manifest; `measure_overhead.py` checks its sha, does 1 warm-up and n samples, and writes the samples where g0-verdict reads them | AD-24; validation-harness-design §3.3; project-structure §5.1 | check_provenance + container run |
| Q3 | The banner shows each phase median with its n; leg (e) is report-only while no budget is fixed; with a budget it passes on normal samples and FAILS on an injected slowdown (the harness flag only, never product code); a basis mismatch or missing samples is reported, never silently passed | AD-24; SPEC CAP-8 | external (report-only / pass / injected fail / basis mismatch / missing) + one local run |
| Q4 | ci.yml: the headless job measures and uploads the samples; g0-verdict downloads them; the CI workflow stays valid | project-structure §5.1 | ci.yml review + CI after the push |
| Q5 | (a) Every in-FreeCAD scorer/collector that fails as `__main__` on 26.3 runs under the guard (proven failing first, in the container); runner hashers exist for `verify_export_stl`, `verify_export_3mf`, `verify_render_tone`; EVERY registry entry equals the runner hasher after a container re-score (no hand edits) | decision 25; deferred-work (validator hasher entries) | external + container |
| Q6 | (b) The offline registry takes `mutating` from the catalog spec: `document_open` / `document_close` carry `readOnlyHint: false` | decision 35 RT-3 | external |
| Q7 | Additive contracts only; schemas drift-clean; no new status; import rule holds | AD-17, AD-28, AD-1 | `gen_schemas --check`, check_status_vocab, check_imports |
| Q8 | Gates green: external in an export, full infc, both sweeps, the g0 commands of ci.yml run as CI runs them | ci.yml | counts |

Levels marked RUN: Unit (external), Integration (container infc), E2E (sweeps, g0 gate commands, overhead measurement). UAT: BLOCKED (no GUI path changes).
