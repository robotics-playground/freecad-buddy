# Epic 14 Context: GUI Responsiveness and MCP Call Latency

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Cut the bridge's own cost per call and stop lost calls. In two weeks of real modeling, agents made 880 calls that took 6.4 h. One `sketch_create` took 24.6 s on FreeCAD 26.3, and 65% of that was bridge safety work (fingerprint, rollback snapshot). All work runs on the FreeCAD Qt main thread and a recompute holds the GIL, so the window freezes for the whole call. Claude Code aborted or backgrounded silent calls, and `script_exec` hit its 30 s limit often. The epic makes each mutation cheaper, keeps long calls alive, lets agents chain and batch edits, lets them freeze heavy objects, and adds a harness budget so the overhead cannot grow back unnoticed. Epic-close check: replay the reference workload on 26.3; a small mutation costs at least 50% less than the same-container baseline, and no call is aborted for silence.

## Stories

- Story 14.1: Write the rollback snapshot as binary BRep with low compression
- Story 14.2: Reuse `App::Link` entries in the fingerprint cache
- Story 14.3: Move CI, canary, UAT container and addon metadata to FreeCAD 26.3 (14.3b: infc port, reference re-capture, pins)
- Story 14.4: Queue limit, `bridge.busy` refusals and per-call run budgets (14.4b: no new call while a timed-out call still runs)
- Story 14.5: Progress notifications while a call is queued or running
- Story 14.6: Publish `readOnlyHint` from the catalog `mutating` flag
- Story 14.7: `recompute: false` edits, the unverified set and the automatic close (14.7b: stale-shape warnings)
- Story 14.8: `document_batch`, many typed steps as one mutation
- Story 14.9: `feature_freeze` and `feature_unfreeze`
- Story 14.10: Bridge overhead budget leg in the harness

## Requirements & Constraints

- Rollback proof stays sound: digest equality, else equal mass-property invariants, else restore from snapshot and re-verify. Exactly one `fingerprint()`; mass properties stay on every entry.
- No new terminal status member. Schema changes are additive only; regenerate and drift-check JSON Schemas.
- No thread inside FreeCAD serves calls or computes geometry during a recompute. The queue and progress live in the process that owns the `RpcClient` (GUI MCP proxy, headless front).
- Ring rules hold: `contracts/` stdlib only; FreeCAD through `usecases/shim.py`; `FreeCADGui` only in `hosts/`.
- FreeCAD never runs on the host. Every infc test, timing bench and UAT runs in `fcb-desktop` (FreeCAD 26.3 since 14.3). Timing targets are before/after ratios in the same container on the same image, on a private copy of the reference document; absolute research numbers are reported beside, not graded.
- Reference document `sherpa-pico-sensor.FCStd` is read-only and not committable. Copy it into a `tests/uat/run/<run>/` folder first. CAP-8 needs its own committed fixture.
- Non-goals: worker-process bake, proxy read cache, async recompute and the upstream GIL fix, lazy mass properties in the fingerprint, dropping the snapshot.
- Overhead leg (14.10) success: the harness reports per-phase overhead on the committed fixture with its n; the budget is fixed from the first measurement after 14.1/14.2; then an injected slowdown fails the budget leg. Until the budget is fixed, the leg reports only.

## Technical Decisions

- **Snapshot:** `saveCopy` runs with `SaveBinaryBrep=true` and low `CompressionLevel`, set only around the call and restored after, so `document_save` keeps operator settings.
- **Fingerprint link cache:** a Link entry is keyed on its target's entry from the same pass plus all its own input properties; cross-document links are recomputed every pass; rollback proofs and the `document_undo` check bypass the link cache.
- **Version:** FreeCAD 26.3.x only. CI pins `freecad=26.3` exactly (a dev build sorts above it). The canary uses the weekly GitHub AppImage. Capability probes, never version-string checks. Headless render builds its own Coin scene from shapes; GUI mode uses `subgraphFromObject`. Never start a GUI app inside the headless worker.
- **Queue and budgets:** a call still queued at `QueueLimit` (default 60 s) gets `TIMEOUT`, `detail.code` `bridge.busy`, `detail.data.started: false`, so it is safe to re-send. Only a sent call past its run limit is quarantined. Read timeout = run budget + fixed margin (GUI), = run budget (headless). `script_exec` takes `timeout_s` (default 120 s) capped by `ScriptExecMaxTimeout` (default 600 s); over the cap is `INVALID_INPUT`, never clamped. No mutation is retried automatically.
- **Progress:** the queue owner sends `notifications/progress` every 5 s ("queued"/"running", elapsed) only when the client sent a `progressToken`.
- **readOnlyHint** = `not ToolSpec.mutating`, derived in one place. `export_*` and `view_fit_viewport` are mutating. `verify_sketch` and `verify_recompute` stay read-only although they may commit the close.
- **Deferred edits:** `recompute: false` commits with no recompute or post-verify; the result is marked `deferred: true`; touched objects join a per-document unverified set (seeded on open from `Touched`). Before any recomputing call takes its gate fingerprint, a `close unverified` transaction recomputes and verifies the set; a failed close refuses with `unverified.close_failed`. A failed deferred edit aborts without recompute and proves rollback by digest equality. One "reads geometry" flag per typed mutating tool.
- **Batch:** one AD-5 mutation for all steps; a failure rolls back the whole batch and names `failed_step`; created names are checked unique before start; budget = sum of step budgets. With `recompute: true` each step is recomputed and fully post-verified inside the one transaction. Lifecycle tools, `script_exec`, preview, freeze tools and the batch itself are never steps. Target: a batch of N steps costs about one single call plus a small per-step allowance.
- **Freeze:** GUI host only; drives `Std_ToggleFreeze` idempotently and restores the human's selection. Frozen = `getStatusString() == "Freezed"`, one detector. Outside the AD-5 bracket; undo does not revert it; unfreeze puts objects into the unverified set. Every mutation result lists frozen objects; `verify_*`/`export_*` warn when one is in scope.
- **Overhead leg (14.10):** measures four `run_mutation` phases (gate fingerprint, snapshot, fingerprint after, post-verify) with `time.perf_counter` hooks returned only on request; `recompute()` and the op body are reported, not counted. Inputs fixed together in `benchmarks/overhead/budget.yaml`: `budget_ms` (null until fixed), fixture `overhead/reference.FCStd` + `fixture_sha256`, host `ci.yml/headless`, op `sketch_create`, n=20 after one discarded warm-up. The fixture has at least one `App::Link` and one PartDesign Body, is authored on 26.3, and has a provenance manifest. Verdict: median four-phase sum over `budget_ms` fails the leg; a different host or fixture hash reports only. The banner shows the median, n, the budget, the basis and the per-phase split. CI: the `headless` job measures the samples; `g0-verdict` reads them through `runner.py ci-check`.

## Cross-Story Dependencies

- 14.10 depends on 14.1 and 14.2 (the budget is fixed from the first measurement after them) and on 14.3 (CI host on 26.3). After 14.10, the feature branch is pushed once and the CI result is read.
- Items handed to 14.10 by earlier stories: benchmark scorer scripts fail when run as `__main__` under 26.3 `freecadcmd`; the runner has no source hasher for `verify_export_stl`, `verify_export_3mf` and `verify_render_tone`, so `ci-check` cannot flag them stale; the runner builds `document_open`/`document_close` specs with default `mutating=False`; the whole typed-call CAP-7 measurement and the `seat_plug` null-shape-on-parameter-change item (snapshot rollback on the reference copy takes about 190 s, past the 120 s budget).
- 14.7 owns the unverified set, the close, the reads-geometry flag and the frozen detector that 14.8 and 14.9 reuse. 14.4 owns the queue and budget function that 14.5 and 14.8 reuse.
