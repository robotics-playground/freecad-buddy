# Epic 14 Context: GUI Responsiveness and MCP Call Latency

<!-- Compiled from SPEC-gui-responsiveness and the code at e8aac7ea. Line numbers verified against e8aac7ea. -->

## Goal

Cut the bridge's own cost per call and stop lost calls. Evidence: 880 calls in two weeks (2026-11-25 .. 2026-12-09) took 6.4 h. One `sketch_create` takes 24.6 s on FreeCAD 26.3; 65% is bridge safety work (fingerprint 8.1 s, snapshot 4.1 s). All work runs on the Qt main thread and a recompute holds the GIL, so the window freezes for the whole call. About 20 silent calls were aborted or backgrounded; `script_exec` hit its 30 s limit 55 times.

Contract (read in full before any Story): `_bmad-output/specs/spec-gui-responsiveness/`

| File | Holds |
|------|-------|
| `SPEC.md` | CAP-1 .. CAP-8, constraints, non-goals, success signal |
| `stories.yaml` | 10 Stories (ids 1..10 become 14.1 .. 14.10, same order) |

Companions (the contract with the SPEC): spine `ARCHITECTURE-SPINE.md` (AD-4, AD-5, AD-6, AD-11, AD-24, AD-27, AD-28, AD-36, AD-37, AD-38, Deferred rows); `design/verification-design.md`, `integration-mcp-freecad.md`, `mcp-tools-design.md`, `data-contracts-design.md`, `project-structure.md`, `validation-harness-design.md`; research `planning-artifacts/research/technical-freecad-gui-freeze-mcp-performance-research-2026-12-09.md` (evidence E1–E8, measured prototypes).

Precedence: installed code > spine > design documents. Where a brief in `stories.yaml` disagrees with the spine, the spine wins (see plan `plan-epic-14.md`, Brief check).

## Capabilities (success line, lowest level that proves it)

FreeCAD rule (user, 2026-12-09): **never run FreeCAD on the host** (no host `freecadcmd`, no host GUI). Every FreeCAD run — infc, timing benches, UAT — runs in `fcb-desktop` through `docker exec -u cua fcb-desktop ...`. Host-only commands that start no FreeCAD (ruff, `pytest tests/external`, the `scripts/` checks, the e2e sweeps that drive the container) stay on the host.

Timing rule for every Story: the research numbers were measured natively on an arm64 Mac. The container is amd64 under Rosetta, so its absolute times are not comparable with them. A Story measures before and after **in the container on the same image**, on a private copy of the reference document, with an isolated `FREECAD_USER_HOME` and `FREECAD_BUDDY_WORKDIR`, and proves the **ratio**. An absolute research target (CAP-1 9.3 s, CAP-4 4–5 s, CAP-6 3.2 s, CAP-7 8.1 s) is **NOT RUN** unless a native 26.3 run is allowed again; the Story reports the container value beside it.

| CAP | Success line (short) | Lowest proving level | Stories |
|-----|----------------------|----------------------|---------|
| CAP-1 | `sketch_create` ≤ 9.3 s headless 26.3 (from 24.6 s); Link move changes digest, move back restores it; rollback proofs pass | infc in the container (digest, link keys, forced snapshot restore); container timing bench (ratio; absolute NOT RUN) | 1, 2 |
| CAP-2 | 40 s call with progress passes Claude Code's 30 s idle floor; `bridge.busy` re-send applies once; `script_exec` `timeout_s` 300 completes; over-cap → `INVALID_INPUT` | external (queue, budgets, refusal with fakes); infc (marshal budget); container: Claude Code session through the relay | 4, 5 |
| CAP-3 | `tools/list` `readOnlyHint: true` exactly when `ToolSpec.mutating` is false | external | 6 |
| CAP-4 | CI and UAT on `freecad=26.3`; unrelated VarSet change ≈ 4–5 s (measured 4.3 s), not 32 s; old and new reference values recorded | CI run on GitHub (see plan Q2); container timing bench, 1.1.4 image vs 26.3 image (ratio); container UAT suite | 3 |
| CAP-5 | 3 `recompute: false` edits then a recomputing edit → one passing `close unverified`; failing close → `unverified.close_failed`, `started: false`; failing `recompute: false` edit rolls back by digest equality; results list `unverified` | infc | 7 |
| CAP-6 | 4-step batch ≥ 5× faster than 4 calls (3.2 s vs 39.2 s); failing step rolls back all, names `failed_step`; name collision refused before start | infc in the container; container timing bench (the 5× line is a ratio, so it runs) | 8 |
| CAP-7 | Frozen fuse: fin change no rebuild (27 s → 8.1 s); results list `frozen`; `verify_*`/`export_*` warn; double freeze no-op; selection restored; survives save/reopen | infc for frozen-state handling (fixture with `Freeze="1"`); container GUI UAT for the tools | 9 (7 for the shared state) |
| CAP-8 | Per-phase overhead with n on a committed fixture; budget fixed after first post-CAP-1 measurement; injected slowdown fails the leg | external (leg verdict); infc (phase hooks); CI `headless` + `g0-verdict` (see plan Q2) | 10 |

Success signal (`SPEC.md` "Success signal"): replay the research workload on 26.3; small mutation ≤ 9.3 s, no aborted or backgrounded call. This is an epic-close check, not a Story check.

## Constraints

- AD-5 rollback proof stays sound. AD-6: one `fingerprint()`, mass properties stay on every entry. AD-17: no new status member. AD-28: additive schema changes only (no `fcb.mutation/3`).
- No thread inside FreeCAD serves calls or computes geometry during a recompute. Work that must go on during a freeze (queue, progress) lives in the proxy or the headless front.
- AD-1 rings: `contracts/` stdlib only; FreeCAD through `usecases/shim.py`; `FreeCADGui` only in `hosts/` (freeze tools live in `hosts/gui_addon/`).
- UAT runs in `fcb-desktop`, never on the host. Stories after 14.3 run UAT on 26.3.
- Reference document is read-only: `/Users/tannt/Work/GIT/Personal/Sources/3d-printer-ender2v2/versions/v4/cad/sherpa-pico-sensor/sherpa-pico-sensor.FCStd`. Copy it to a private path first. It is not committable; CAP-8 needs its own committed fixture.

Non-goals (`SPEC.md`): worker-process bake; proxy read cache; async recompute and the upstream GIL fix; lazy mass properties in the fingerprint; dropping the snapshot.

## Measured targets (research, FreeCAD 26.3, headless, copy of the reference document)

| Item | Before | After | Source |
|------|--------|-------|--------|
| `sketch_create` total | 24.6 s | 15.3 s with link cache (1a); 13.2 s plus lazy mass props (1b, **non-goal**); 9.3 s plus binary snapshot (2) | Experiment results 1a, 1b, 2, "1+2" |
| Cached fingerprint, nothing changed | 3.8 s | 0.00 s with link cache | E4, 1a |
| `fingerprint(fresh=True)` | 13.0 s | unchanged (proof path) | E4 |
| `saveCopy` snapshot | 4.7 s (level 7) | 1.9 s (`SaveBinaryBrep=true`) | E4 |
| VarSet change not read by the fuse | 32.4 s (1.1.4) | 4.2–4.3 s (26.3) | E5 |
| VarSet change read by the fuse | — | 27.0 s (fuse rebuilt 17–20 s) | E5 |
| 4 sketches | 39.2 s (4 calls) | 3.2 s (one bracket) | Experiment 3 |
| 4 edits | 11.3 s (recompute each) | 3.0 s (one recompute) | Experiment 4 |
| Fin change, fuse frozen | 27 s | 8.1 s | SPEC CAP-7 |
| Claude Code idle limit | 30 s abort without progress | finished with progress every 1 s | Experiment 6 |

Expected `sketch_create` without the non-goal 1b: about 24.6 − 9.3 − 3.9 = **11.4 s**, not 9.3 s. See plan Q1.

## Per-Story contract pointers (verified at e8aac7ea)

| Story | Contract | Code it changes today | AD-n |
|-------|----------|-----------------------|------|
| 14.1 Binary BRep snapshot | `verification-design.md` §1.2.1 | `usecases/transaction.py:717-718` (`temp_snapshot_path`, `document.saveCopy(snapshot_path)` in `_bracket`); snapshot path `:110`; restore `:345` `_restore_from_snapshot`; proof `:363` `_prove_rollback`. Parameters: `User parameter:BaseApp/Preferences/Document` `CompressionLevel`, `SaveBinaryBrep` (FreeCAD `Document.cpp:1971,2041`). Wrapper `snapshot_save_settings()` sets, then restores or removes the keys in `finally`. Shim owns the parameter calls. | AD-5, AD-25 |
| 14.2 Link-aware fingerprint cache | `verification-design.md` §2.2–§2.3 | `usecases/fingerprint.py:378` `_ENTRY_CACHE`, `:382` `_entry` (`isEqual` reuse), `:394` `fingerprint(doc, fresh)`, loop `:415-433` (Name order; links must be processed after their targets, digest order unchanged). New `link_cache=False` for `document_undo` checks: `usecases/documents.py:670`, `:678`. Proofs already pass `fresh=True`: `transaction.py:410`, `:419`. Gate fingerprint: `usecases/confirm.py:367`. | AD-6 |
| 14.3 FreeCAD 26.3 move | spine AD-11 + Deferred row "Move the UAT container…"; `project-structure.md` §3, §5.1, §5.2 | `.github/workflows/ci.yml:86` (`freecad: "1.1.3"`), `:191` (`freecad=1.1.3`); `.github/workflows/canary.yml` `create-args: freecad>=2026` (to weekly GitHub AppImage); `tests/close-loop/docker/Dockerfile:2` comment, `:62-65` (`FREECAD_VERSION`, `FREECAD_APPIMAGE` with `-py311`, `FREECAD_SHA256`); Qt AT-SPI rebuild pinned to Qt 6.8.3 `:15-17`, `:87-88` (must match the 26.3 AppImage's Qt); `requirements-site.txt` hashes (must match the 26.3 AppImage's Python); `addon/package.xml:6` `<freecadmin>1.1</freecadmin>`. `v1-1` user-data paths in `scripts/automation/fcb_py.sh`, `uat_watchdog.py`, `run_mcp_e2e.py`, `src/freecad_buddy/adapters/rpc_client.py` (`_appdata_dir`), `tests/uat/runner/README.md`, `tests/uat/probe/README.md`, `tests/external/test_fcb_py_wrapper.py`, `test_uat_runner_container.py`, `test_uat_watchdog.py`, `test_operator_settings.py`, `test_rpc_client.py`. Unit list of `query_parameters` reserved names must match the 26.3 lexer (`tests/external/test_parameters_contract.py`). List, do not edit, `CLAUDE.md:196` ("FreeCAD 1.1.4"). | AD-11, AD-13, AD-16 |
| 14.4 Queue limit, `bridge.busy`, run budgets | AD-27, AD-4; `integration-mcp-freecad.md` §2.4, §2.5, §3.1; `mcp-tools-design.md` §1.3, §5 rule 8; `data-contracts-design.md` §3.1 | Queue today is a plain lock: `hosts/rpc_proxy.py:98` `lock = threading.Lock()`, handler `:101-104` `with lock: return client.call(name, params)`, mesh verify `:37`. Budgets: `hosts/rpc_proxy.py:79` `call_budgets()` (catalog-fixed). GUI read timeout fixed: `adapters/rpc_client.py:37` `_DEFAULT_READ_TIMEOUT_S = 130.0`; GUI client `hosts/gui_external/entry.py:145` `RpcClient(pin=True)`. Headless front already per call: `hosts/headless/entry.py:115-116` `budget_s = self._budgets[method]` → `read_timeout_s=budget_s`. Listener marshal: `adapters/rpc_listener.py:487-488` `method.timeout_s`. In-FreeCAD exec bound: `hosts/tool_catalog.py:2198-2215` `bound_off_main_thread(raw, spec.timeout_s)`. `script_exec` spec `hosts/tool_catalog.py:1532`, `timeout_s=30.0` at `:1579` (AD-4 default is 120). Settings: `usecases/operator_settings.py`, `hosts/gui_addon/preferences.py` (`QueueLimit`, `ScriptExecMaxTimeout`). | AD-27, AD-4, AD-17 |
| 14.5 Progress notifications | AD-27; `integration-mcp-freecad.md` §2.4 | GUI proxy `hosts/gui_external/entry.py:59-66` `_call_tool` (`anyio.to_thread.run_sync`); headless stdio `adapters/mcp_server.py:241` `build_server`, `:265` `_call_tool`. UAT relay `scripts/automation/mcp_cache_proxy.py:310-322` `_send` builds `CallToolRequestParams(name, arguments)` with no `_meta`, so the `progressToken` never reaches the container proxy and no progress comes back (`:451-460`). | AD-27 |
| 14.6 `readOnlyHint` | AD-37; `mcp-tools-design.md` §6; `integration-mcp-freecad.md` §2.5 | One place: `adapters/mcp_server.py:96-102` `_tool_for` (used by both servers via `registered_tools` `:105`). Flag: `hosts/tool_catalog.py:78` `mutating`. Today 37 tools mutating, 19 read-only (count at e8aac7ea; `export_*`, `view_fit_viewport` mutating). Relay keeps annotations (`mcp_cache_proxy.py:287` `model_dump(by_alias=True)`). | AD-37 |
| 14.7 `recompute:false`, unverified set, close | AD-5; `verification-design.md` §1.4, §1.7, §4; `mcp-tools-design.md` §1.4, §5; `data-contracts-design.md` §3.1, §9.2, §9.3 | Bracket `usecases/transaction.py:684` `_bracket` (recompute `:733`, abort recompute `:780`, `:786`); gate fingerprint `usecases/confirm.py:324` `gate_mutation` called at `usecases/sketches.py:577` and `usecases/features.py:410` (the close must run before these). Set owner `usecases/documents.py:378` `DocumentRegistry`; seed in `document_open` `:499`; `document_recompute` `:571`; `document_undo` `:597` (re-seed). `_RECOMPUTE_ERROR_STATES` at `usecases/documents.py:206` **and a second copy at `usecases/verify.py:33`** (used by `verify_recompute` `:529-541`). Other recompute sites: `verify.py:442` (`verify_sketch`), `verify.py:536` (`verify_recompute`), `script_exec.py:259`, `features.py:1679` (dress-up op recomputes inside the bracket). Schemas: `scripts/gen_schemas.py`, `contracts/jsonschema/`. | AD-5, AD-28, AD-17 |
| 14.8 `document_batch` | AD-36; `mcp-tools-design.md` §3.10; `verification-design.md` §1.5; `data-contracts-design.md` §4.1 | New use case composing the typed ops with `recompute=False`; one `run_mutation` (`transaction.py:603`). Register in `hosts/tool_catalog.py` `tool_specs()` `:1585`. Preview: `preview_op_table()` `hosts/tool_catalog.py:1291` reads functions from `sketches`/`features` only, so a batch in a new module is not previewable until the table is extended (§3.10 requires it). Run budget = sum of step budgets: needs the per-call budget seam of 14.4. | AD-36, AD-5, AD-10 |
| 14.9 `feature_freeze` / `feature_unfreeze` | AD-38; `mcp-tools-design.md` §3.11; `integration-mcp-freecad.md` §5; `verification-design.md` §1.6 | New: `shim.is_frozen` (or reuse 14.7's) in `usecases/shim.py`; tool code in `hosts/gui_addon/` (needs `FreeCADGui`); registration only when the `gui` capability is true. `Std_ToggleFreeze` in FreeCAD `src/Gui/CommandFeat.cpp`. | AD-38, AD-1 |
| 14.10 Overhead budget leg | AD-24; `validation-harness-design.md` §3.3; `project-structure.md` §5.1 | Phase clocks in `usecases/transaction.py` `run_mutation`/`_bracket`; new `benchmarks/overhead/budget.yaml` and fixture `benchmarks/overhead/reference.FCStd` (no committed fixture holds an `App::Link` today: 0 of 75 `.FCStd` under `benchmarks/` and `tests/`); provenance manifest in `benchmarks/_registry/provenance/`; runner `benchmarks/runner.py`; CI `headless` + `g0-verdict` jobs in `.github/workflows/ci.yml`. Prior art: `scripts/automation/time_mutation_overhead.py`. | AD-24, AD-16, AD-13 |

## Shared seams (one owner, later Stories reuse)

| Seam | Owner Story | Users | Rule |
|------|-------------|-------|------|
| Snapshot write settings `snapshot_save_settings()` | 14.1 | 14.7 (short bracket still snapshots), 14.8, 14.10 (phase clock) | Set only around `saveCopy`, restore in `finally`. |
| Link key in the fingerprint cache; `link_cache=False` | 14.2 | 14.7 (digest-equality proof uses `fresh=True`), 14.10 | Proofs and the undo check never read the link cache. |
| Queue owner (the `RpcClient` owner: GUI proxy, headless front) | 14.4 | 14.5 (progress ticks read queued/running state), 14.8 (batch budget) | One queue per process, in `hosts/rpc_proxy.py`; never inside FreeCAD. |
| Per-call run budget `budget(tool, params)` | 14.4 | 14.5, 14.8 (sum of step budgets), listener marshal, `bound_off_main_thread` | One function; read timeout = budget + 5 s (GUI), = budget (headless). |
| Unverified set (per document handle, `documents` use case) | 14.7 | 14.8 (batch joins it, close before batch), 14.9 (frozen members stay) | Close runs before the gate fingerprint. |
| "Reads geometry" flag per step tool | 14.7 (defines it) | 14.8 (batch recompute-before-step) | One declared flag per typed mutating tool, never a guess. |
| `frozen` list + frozen detector `shim.is_frozen` | 14.7 (reports `frozen`, skips frozen in the close) | 14.9 (tools), 14.8 (results) | `getStatusString() == "Freezed"`; one detector. |
| Stale-shape warnings (`stale.unverified`, `stale.frozen`) | 14.7 | 14.9 | Scope = objects measured or written + `OutListRecursive`. |
| Additive result fields `unverified`, `frozen`, `deferred`, `warnings`, `failed_step` | 14.7 / 14.8 | all later | AD-28: regenerate schemas, `gen_schemas.py --check`. |
| Phase clocks in `run_mutation` | 14.10 | — | Returned only on request; production results unchanged. |

Test fixture for frozen state without a GUI: FreeCAD reads `Freeze="1"` from `Document.xml` on load (`src/App/Document.cpp:1687-1690`, written at `:1452`). A headless test can save a document, set the attribute in the zip, and reopen it frozen. No Python setter exists for the freeze bit.

## Shared modules (merge-conflict risk)

One Story at a time is the default. Serialize work on these files and rebase before review.

| File | Stories | Note |
|------|---------|------|
| `usecases/transaction.py` | 1, 7, 8, 10 | Snapshot settings, short bracket, batch op, phase clocks |
| `usecases/fingerprint.py` | 2 | — |
| `usecases/documents.py` | 2, 7 | `link_cache=False` in undo; unverified set, seeding, close |
| `usecases/sketches.py`, `usecases/features.py` (4,452 lines) | 7, 8 | `recompute` flag in every typed op; retro A8 asks for a split when a feature Story touches it |
| `hosts/tool_catalog.py` | 4, 6 (read only), 7, 8, 9 | `script_exec` spec, `recompute` in schemas, reads-geometry flag, new tools |
| `hosts/rpc_proxy.py`, `hosts/gui_external/entry.py`, `hosts/headless/entry.py` | 4, 5 | Queue, budgets, progress |
| `adapters/rpc_listener.py`, `adapters/rpc_client.py` | 4 | Per-call marshal and read timeouts |
| `adapters/mcp_server.py` | 5, 6 | Progress in stdio `_call_tool`; annotations in `_tool_for` |
| `mcp-tools-design.md` and counts table | 7, 8, 9 | Mark "planned" sections built |
| `tests/uat/testcases/*.md`, `tests/uat/scenarios/*.json` | 3 (re-capture), 7, 8, 9 | Encode new behaviour in the Story that changes it |

## Test pyramid and gates

Levels, lowest first:

1. External unit — `uv run pytest tests/external -q` (no FreeCAD).
2. In-FreeCAD (infc) — container only: `docker exec -u cua fcb-desktop sh -c 'mkdir -p /tmp/fcb-infc && cd /tmp/fcb-infc && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-infc/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-infc/workdir /opt/freecad/AppRun freecadcmd -u /tmp/fcb-infc/user.cfg -s /tmp/fcb-infc/system.cfg /repo/tests/run_tests.py'`. Not run at planning (read-only container rule); no baseline exists. Risks: `/repo` is read-only, so a test that writes into the repo fails; the installed `Mod/FreeCADBuddy` may shadow `/repo/src`, and the image installs `dist/addon/`, not the working tree. Check which `freecad_buddy` copy a test imports. Never run it with the host `freecadcmd`.
3. E2E — `uv run python scripts/automation/run_mcp_e2e.py` and `run_mcp_edge_cases.py` from the host `uv` env against the container H1 host (they take no flags; `--help` runs the sweep). Timing benches: in the container, `docker exec -u cua fcb-desktop fcb-py <bench>.py` or `/opt/freecad/AppRun freecadcmd <bench>.py`, on a reference copy placed under `tests/uat/run/<run>/` (the only writable host-visible folder).
4. Container UAT — `fcb-desktop` only. `uv run python scripts/build_addon.py --release`, then `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f tests/close-loop/docker/compose.yaml up -d --build`, then `docker exec -u cua fcb-desktop fcb-freecad start`. Runner: `docker exec -u cua fcb-desktop fcb-py /repo/tests/uat/runner/run.py <scenarios> --out /repo/tests/uat/run/<run>/runner` (stop FreeCAD first). Visual check mandatory.

Gates every Story runs: `uv run ruff check .` · `uv run python scripts/check_imports.py` · `uv run python scripts/check_status_vocab.py` · `uv run python scripts/gen_schemas.py --check` · `uv run python scripts/check_provenance.py` · `uv run python scripts/check_skill_shape.py` · `uv run pytest tests/external -q` · infc suite.

Baseline at e8aac7ea (full lists in `plan-epic-14.md`; do not chase them unless the Story owns them):

- ruff, check_imports, check_status_vocab, gen_schemas --check, check_provenance, check_skill_shape: pass.
- `pytest tests/external`: 18 failed, 2108 passed, 4 skipped. All host-environment failures: macOS bash 3.2 has no `mapfile` (`test_fcb_cua_wrapper.py` 13, `test_fcb_py_wrapper.py` 2), macOS appdata path (`test_rpc_client.py` 1), Rosetta process path (`test_uat_runner_container.py` 1), FreeCAD reference clone at main `4fc66f7` instead of the committed pointer (`test_parameters_contract.py` 1).
- infc: **no baseline.** A host 26.3 run at planning was discarded under the no-host-FreeCAD rule. The first Story that runs infc in the container records the 1.1.4 baseline; 14.3 records the 26.3 baseline. Lead for 14.1 and 14.3 (from the discarded run, unverified): on 26.3 the abort may restore what the forced-snapshot plants expect to stay broken, so those tests may stop reaching the snapshot path; undo-mode, int32-range, 3MF and STEP-schema tests may change on 26.3.

Per Story (the lowest level that proves each success line is in **bold**):

| Story | External | infc | E2E / timing | Container UAT |
|-------|----------|------|--------------|---------------|
| 14.1 | settings restore helper with a fake parameter store (key absent before → removed after) | **container: forced rollback through the snapshot path restores and proves; operator `CompressionLevel`/`SaveBinaryBrep` unchanged after a mutation and after `document_save`** | **container bench: snapshot before/after ratio (research 1.1.4: 7.4 s → 1.9 s)**; absolute NOT RUN | forced rollback, `document_save` keeps settings; visual check |
| 14.2 | — | **container: link move changes digest, move back restores; `LinkTransform`, `ElementCount`, sub-element, placement, scale each change it; cross-document link recomputed; rollback and undo use no link cache** | **container bench: cached fingerprint before/after; `sketch_create` with 14.1 (ratio; target per Q1)**; absolute NOT RUN | document with links, mutate + undo; visual check |
| 14.3 | **CI yaml pins (`freecad=26.3` exact; canary AppImage)**; `v1-1` path tests | **full suite in the container on 26.3 (baseline before and after the move)** | **container bench: VarSet change, 1.1.4 image vs 26.3 image**; e2e sweeps on new container | **full UAT suite on 26.3; re-captured references with old/new values**; CI run NOT RUN without push (Q2) |
| 14.4 | **queue: refusal at limit with `bridge.busy`, `started: false`, no suspect mark; re-send applies once; budget function; over-cap and ≤0 → `INVALID_INPUT`; read timeout = budget + 5 s (GUI) / = budget (headless)** | **`script_exec` `timeout_s` 300 completes under the listener marshal** | e2e: long `script_exec` over H1 | busy refusal and long script through the GUI proxy |
| 14.5 | **ticker sends `queued`/`running` every 5 s only with a `progressToken` (fake session)** | — | — | **Claude Code session: 40 s `script_exec` finishes past 30 s** (needs relay forwarding, see plan) |
| 14.6 | **`tools/list` annotations equal `not mutating` for every tool, both servers** | — | — | Claude Code runs two reads side by side (observe only) |
| 14.7 | schema regeneration; refusal shape | **3 deferred edits + recomputing edit → one passing close; failing close refusal; failing deferred edit digest-equal rollback; `unverified`/`frozen` fields; frozen Touched not an error (fixture with `Freeze="1"`); warnings in `verify_*`/`export_*`** | e2e: `recompute: false` on wire | **CAP-5 live on 26.3** |
| 14.8 | step validation, name collision, batch schema | **whole-batch rollback with `failed_step`; recompute before geometry-reading step; batch `recompute: false` joins the set** | **container bench: 4-step batch vs 4 calls ≥ 5×** | **4-step batch on 26.3, visual check** |
| 14.9 | registration only with `gui` capability | frozen detection via fixture | — | **freeze/unfreeze idempotent, selection restored, save/reopen, fin change ratio (27 s → 8 s class)** |
| 14.10 | **leg verdict: `budget_ms: null` reports; injected slowdown fails; wrong host or fixture hash reports only** | **phase clocks sum matches wall time; production result unchanged** | **report on fixture with n**; budget fix on the CI host NOT RUN without push (Q2) | — |

## Environment

Read `_bmad-output/implementation-artifacts/epic-14-status.md#Environment` before any command. Shared resources: container `fcb-desktop`, image `fcb-desktop:local`, port 18765 (owner: current Story's verifier, one Story at a time); `tests/uat/run/` new run folders only; `dist/addon/` written only by `build_addon.py`. Never open or save the original reference document. The container sees only `/repo` (read-only) and `tests/uat/run/` (writable), so a bench copies the reference document on the host (file copy, no FreeCAD) to `tests/uat/run/<run>/` and opens it in the container as `/repo/tests/uat/run/<run>/...`; that copy is never committed. No FreeCAD runs on the host, ever. `scripts/automation/run_mcp_e2e.py` has no `--help`: any call runs the full sweep against the container.
