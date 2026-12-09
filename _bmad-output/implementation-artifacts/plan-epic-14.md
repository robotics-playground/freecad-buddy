# Plan: Epic 14 (GUI responsiveness and MCP latency)

Planner: planner-epic-14. Commit: e8aac7ea. Date: 2026-12-09.
Context file: `_bmad-output/implementation-artifacts/epic-14-context.md`.

## 0. Readiness verdict

**CONCERNS.** The stories trace to CAP-1..CAP-8 and to recorded ADs. Every decision the stories need is in the spine or a design doc. Three items need a user decision before the affected Story (section 8). No story needs re-slicing.

Traceability: CAP-1 → 14.1, 14.2. CAP-2 → 14.4, 14.5. CAP-3 → 14.6. CAP-4 → 14.3. CAP-5 → 14.7. CAP-6 → 14.8. CAP-7 → 14.9 (shared state from 14.7). CAP-8 → 14.10. No orphan story. No orphan CAP.

## 1. Context file

Written: `_bmad-output/implementation-artifacts/epic-14-context.md`. It holds the goal, per-Story pointers with `file:line`, shared seams, shared modules, measured targets, test pyramid, gates and baseline.

## 2. Dependency check of the story order

Order 14.1 .. 14.10 holds. No Story needs a later one.

| Story | Needs | Why |
|-------|-------|-----|
| 14.1 | — | Snapshot settings only (`transaction.py:717-718`). |
| 14.2 | 14.1 (timing only) | The combined `sketch_create` target is measured with both. Code is independent (`fingerprint.py`). |
| 14.3 | 14.1, 14.2 (soft) | Re-captured references and the full 26.3 UAT then cover both. |
| 14.4 | — | Queue and budgets in the `RpcClient` owner. Runs after 14.3, so its UAT is on 26.3. |
| 14.5 | 14.4 | Progress reports the queue's `queued`/`running` state that 14.4 builds (`hosts/rpc_proxy.py`). |
| 14.6 | — | One line in `adapters/mcp_server.py:96-102`. Edits the same file as 14.5; keep them serial. |
| 14.7 | 14.3 | Frozen fixtures and UAT on 26.3 (spine: stories after CAP-4 run UAT on 26.3). Defines the "reads geometry" flag, the unverified set and the `frozen` list. |
| 14.8 | 14.4, 14.7 | Batch budget = sum of step budgets needs 14.4's per-call budget seam (listener marshal and read timeout). Batch recompute rule needs 14.7's flag; batch `recompute: false` needs 14.7's set. |
| 14.9 | 14.3, 14.7 | `Std_ToggleFreeze` and `"Freezed"` are verified on 26.3. `frozen` reporting, close skip and stale warnings come from 14.7. |
| 14.10 | 14.1, 14.2, 14.3 | AD-24 fixes the budget after the AD-5/AD-6 overhead changes. The fixture must be authored on 26.3 (AD-11). |

Order notes (no change needed):

- **O1. 14.1/14.2 behaviour UAT on 1.1.4 now, do not wait.** Their behaviour lines (forced snapshot restore, link digest) do not depend on the version: `SaveBinaryBrep` and `App::Link` exist on 1.1.4 (research E4 measured both versions). 14.3's full UAT on 26.3 then re-covers both.
- **O2. Stories whose UAT must run on 26.3:** 14.3 (by definition), 14.7, 14.8, 14.9, 14.10. 14.4, 14.5, 14.6 come after 14.3 in order, so they also run on 26.3.
- **O3. Timing targets are defined on 26.3:** CAP-1 (14.1, 14.2), CAP-4 (14.3), CAP-6 (14.8), CAP-7 (14.9). FreeCAD runs only in the container now. The container is amd64 under Rosetta; the research numbers are native arm64. So each Story proves the ratio (before/after on the same image). An absolute research target is NOT RUN, and the Story reports the container value beside it.
- **O4. 14.7 before 14.9 works without a GUI.** FreeCAD reads `Freeze="1"` from `Document.xml` on load (`docs/references/FreeCAD/src/App/Document.cpp:1687-1690`). An infc test can patch that attribute into a saved file and reopen it frozen. No Python setter for the freeze bit exists.
- **O5. 14.3 is the largest Story.** Beyond the pins it must port the infc suite to 26.3 (no baseline exists yet; see section 3), match the Qt AT-SPI rebuild and the site-package hashes to the 26.3 AppImage, and move every `v1-1` path. The leader may split the port work after 14.3 records the container baselines (1.1.4 before, 26.3 after). Leader decision, not a re-slice now.
- **O6. Order problem: CAP-1 timing before 26.3 is in the container.** CAP-1 is defined on 26.3. With no host FreeCAD, 14.1 and 14.2 can only time on the 1.1.4 image, so their CAP-1 timing line cannot be proven in their own Story. Options: (a) move 14.3 first (`stories.yaml` order 3, 1, 2, 4..10); every later Story then tests and times on 26.3, and 14.3's infc baseline comes first, which 14.1 needs anyway (see B7). (b) Keep the order; 14.1/14.2 prove behaviour plus a 1.1.4 ratio, and 14.3 re-times `sketch_create` on 26.3 to close CAP-1. **Recommended: (a).** Evidence: AD-11 makes 26.3 the only supported build; SPEC "stories after CAP-4 run UAT on 26.3"; research E4 shows 1.1.4 and 26.3 snapshot costs differ (7.4 s vs 4.7 s at level 7).

## 3. Gate commands (run once at e8aac7ea)

| Command | Result |
|---------|--------|
| `uv run ruff check .` | `All checks passed!` |
| `uv run python scripts/check_imports.py` | `check_imports OK` |
| `uv run python scripts/check_status_vocab.py` | `check_status_vocab OK` |
| `uv run python scripts/gen_schemas.py --check` | `gen_schemas --check OK` |
| `uv run python scripts/check_provenance.py` | `check_provenance OK` |
| `uv run python scripts/check_skill_shape.py` | exit 0 |
| `uv run pytest tests/external -q` | `18 failed, 2108 passed, 4 skipped, 6 warnings in 108.97s` |
| infc, container form: `docker exec -u cua fcb-desktop sh -c 'mkdir -p /tmp/fcb-infc && cd /tmp/fcb-infc && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-infc/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-infc/workdir /opt/freecad/AppRun freecadcmd -u /tmp/fcb-infc/user.cfg -s /tmp/fcb-infc/system.cfg /repo/tests/run_tests.py'` | **NOT RUN.** Reason: the container is read-only for planning (no FreeCAD run allowed). A host 26.3 run was made before the rule change and is discarded. |

Run notes for builders:

- No FreeCAD on the host, ever (user rule). Every FreeCAD gate uses the container form above. Host commands that start no FreeCAD stay on the host.
- Container infc pieces exist (read-only check): `/opt/freecad/AppRun freecadcmd` (FreeCAD 1.1.4, `Revision: 20260928`), `/repo/tests/run_tests.py` visible, `fcb-py` sets `PYTHONPATH=/opt/fcb-site`. Three risks: `/repo` is read-only (a test that writes into the repo fails); the installed `Mod/FreeCADBuddy` may shadow `/repo/src`; the image installs `dist/addon/`, so a change under `src/` needs a rebuild before UAT (infc reads `/repo/src` through `run_tests.py`, which puts `src` first on `sys.path`).
- Set `FREECAD_BUDDY_WORKDIR` and `FREECAD_USER_HOME` to private folders. Without them a run writes `freecad-buddy-workdir/` in its working directory and files in the FreeCAD user data folder. (My discarded host run left a session folder in the repo; I removed it.)
- Timing benches also run in the container: copy the reference document on the host (file copy only) to `tests/uat/run/<run>/`, open `/repo/tests/uat/run/<run>/<copy>.FCStd` in the container. Never commit the copy.
- GitHub `canary` workflow is red on its last two runs (2026-11-30, 2026-12-07). It is allowed to fail; 14.3 replaces it.

### Pre-existing external failures (18, all host environment)

- `tests/external/test_fcb_cua_wrapper.py` ×13 and `tests/external/test_fcb_py_wrapper.py` ×2: macOS `/bin/bash` 3.2 has no `mapfile` (`fcb_cua.sh: line 46: mapfile: command not found`).
- `tests/external/test_rpc_client.py::test_Should_find_the_versioned_freecad_dir_When_no_appdata_variable_is_set`: macOS appdata path.
- `tests/external/test_uat_runner_container.py::test_Should_find_the_server_by_its_executable_When_the_late_session_script_polls_the_process`: Rosetta.
- `tests/external/test_parameters_contract.py::test_Should_list_every_ascii_unit_and_constant_of_the_lexer_When_checking_reserved_names`: the local FreeCAD reference clone is at main `4fc66f7` (not the committed pointer), whose lexer has new units (`Nmm`, `mT`, `uA`, ...). 14.3 must align the list with the 26.3 lexer.

Full list: Appendix A.

### infc baseline: none

The host 26.3 run made at planning is **discarded** (user rule: no FreeCAD on the host). No container infc baseline exists, because the container was read-only for this plan. The first Story that runs infc records the 1.1.4 baseline in the container; 14.3 records the 26.3 baseline after the move. Builders compare against that baseline, never against host numbers.

## 4. UAT and E2E harness check (no full UAT run)

| Harness | State |
|---------|-------|
| Container `fcb-desktop` | Up, image `fcb-desktop:local`, FreeCAD 1.1.4 (`Revision: 20260928`), `fcb-freecad status` shows pid 1166 and healthz `freecad_pid: 1166`. `fcb-py`, `fcb-freecad` on `PATH`. |
| `scripts/automation/run_mcp_e2e.py` | Works. It has no `--help`: my `--help` call ran the sweep against the container H1 host (`tools/list OK 56 tools`, `query_capabilities freecad=1.1.4`, golden-model checks PASS) until the 60 s bound stopped it. No process was left in the container. It wrote only the ignored `_automation/` report files. |
| `scripts/automation/run_mcp_edge_cases.py` | Not called (same no-flag behaviour expected). |
| `tests/uat/runner/run.py` | Not called. Its README requires stopping the container FreeCAD first, which the lead did not allow. Command in the context file. |
| UAT relay `scripts/automation/mcp_cache_proxy.py` | Forwards `tools/call` without `_meta` (`:310-322`) and relays no `notifications/progress`. Claude Code's `progressToken` therefore never reaches the container proxy. |

Per Story, level that proves each success line (bold = lowest proving level; NOT RUN = missing piece):

| Story | Success line | Unit (external) | Integration (infc) | E2E / timing | UAT (container GUI + cua-driver) |
|-------|--------------|-----------------|--------------------|--------------|-----------------------------------|
| 14.1 | snapshot faster; operator settings kept | settings helper | **container: forced snapshot restore; settings unchanged after mutation and `document_save`** | **container bench, before/after ratio**; absolute 1.9 s NOT RUN (research is native arm64, container is Rosetta) | 1.1.4 now |
| 14.2 | link digest; ≤ 9.3 s with 14.1 | — | **container: link moves, `LinkTransform`, `ElementCount`, sub-element, cross-document** | **container bench, ratio** (target per Q1); absolute ≤ 9.3 s NOT RUN (same reason) | 1.1.4 now |
| 14.3 | CI and UAT on 26.3; VarSet 4–5 s; references re-captured | **workflow pins, path tests** | **container suite, 1.1.4 baseline before, 26.3 after** | **container bench, 1.1.4 image vs 26.3 image (ratio)**; absolute 4–5 s NOT RUN; e2e sweeps | **full suite on 26.3**. CI run: **NOT RUN** without a push (Q2) |
| 14.4 | busy refusal, re-send once, `timeout_s` 300, over-cap | **queue, budgets, refusal, timeouts** | **300 s script under the marshal** | H1 long script | GUI proxy long script and busy refusal |
| 14.5 | 40 s call passes 30 s idle floor | **ticker with fake session** | — | — | **Claude Code session through the relay**: NOT RUN until the relay forwards `_meta` and progress (decided: fix in 14.5) |
| 14.6 | `readOnlyHint` = `not mutating` | **both servers' `tools/list`** | — | — | observe parallel reads |
| 14.7 | close, refusal, digest rollback, `unverified` | schema | **all four lines; frozen via `Freeze="1"` fixture** | wire | 26.3 |
| 14.8 | ≥ 5×; whole rollback; collision | **validation, collision** | **container: rollback, `failed_step`, recompute rule** | **container bench, ≥ 5× ratio** | 26.3, visual |
| 14.9 | no rebuild; `frozen`; warnings; idempotent; selection; save/reopen | registration gate | frozen state via fixture | — | **all lines; timing as ratio** |
| 14.10 | per-phase report with n; budget fixed; injected slowdown fails | **leg verdict** | **phase clocks** | **report on fixture**; budget on CI host: **NOT RUN** without a push (Q2) | — |

## 5. Deferred items Epic 14 touches

`deferred-work.md` holds 113 entries; 112 are `done`. The one open entry, DW-9 (generated schema `$id` and duplicated `$defs`), is not closed by Epic 14. 14.7 regenerates schemas and must not make DW-9 worse.

Spine Deferred rows Epic 14 closes:

- "Move the UAT container and CI pins to 26.3" → 14.3.
- "AD-36 'reads geometry' test per step" → 14.7 (defines the flag), 14.8 (uses it).

Epic 13 retro action items Epic 14 touches (`epic-13-retro-2026-11-26.md`):

- A1 (four unstable timing tests, incl. `test_mcp_cache_proxy` lost session and `test_rpc_listener` clean close): 14.4 and 14.5 edit the files next to them. They passed in this baseline run. Do not add retries or skips.
- A2 (AD-27 worker watchdog for long GIL-holding calls): 14.4 adds the queue limit and per-call budgets; the watchdog stays open.
- A4 (RT3-1, recompute inside the bracket): `usecases/features.py:1679` (dress-up op calls `document.recompute()`). 14.7 and 14.8 meet it: a deferred fillet/chamfer still recomputes in its op. Both carry the reads-geometry flag, so the close runs first; the builder must test that the deferred rollback proof stays digest-equal.
- A8 (split `usecases/features.py`, now 4,452 lines): due "when the next feature Story touches it" — 14.7 touches every typed op. Leader decides whether 14.7 does the split first.

## 6. Brief check (`stories.yaml` `invoke_dev_with` vs spine, design, code)

| # | Story | Brief says | Evidence | Verdict |
|---|-------|-----------|----------|---------|
| B1 | 14.2 | "`sketch_create` 24.6 s -> <= 9.3 s together with story 1" | Research "1+2" = 9.3 s used three prototypes: 1a link cache (−9.3 s), **1b mass properties skipped (−2.1 s)**, 2 binary snapshot (−3.9 s). SPEC non-goal: "Lazy mass properties in the fingerprint"; AD-6: "Mass properties stay on every entry". Without 1b: ≈ 11.4 s. | **Mismatch.** Q1. |
| B2 | 14.4 | "Replace the fixed 130 s read timeout (`adapters/rpc_client.py:37`)" | `rpc_client.py:37` `_DEFAULT_READ_TIMEOUT_S = 130.0` is correct. Only the GUI proxy uses it (`gui_external/entry.py:145`). The headless front already reads per call (`headless/entry.py:115-116`), but from catalog budgets only. Not named in the brief but needed: listener marshal `rpc_listener.py:487-488` (`method.timeout_s`), in-FreeCAD exec bound `tool_catalog.py:2214-2215` (`spec.timeout_s`), `script_exec` default `tool_catalog.py:1579` `timeout_s=30.0` (AD-4: 120). The queue today is the lock at `hosts/rpc_proxy.py:98`, shared by both hosts. | Line correct; scope wider than the brief. |
| B3 | 14.7 | "`documents.py:206` must not treat a frozen Touched object as an error" | `documents.py:206` correct. A second copy `usecases/verify.py:33` feeds `verify_recompute` (`:529-541`). | **Incomplete.** Fix both. |
| B4 | 14.7 | close runs before "any recomputing mutation, recomputing `script_exec`, `verify_sketch` and `document_recompute`" | `verify_recompute` also calls `recompute()` outside `run_mutation` (`verify.py:536`). AD-5 says "Every other bridge path that calls `recompute()` outside `run_mutation` runs the close first" but lists only `verify_sketch` and `script_exec`. Also `verify_sketch`, `verify_recompute` are `mutating=False`, so AD-37 gives them `readOnlyHint: true`, yet with the close they commit a `close unverified` transaction. | **Design gap.** Q3. |
| B5 | 14.5 | "Reproduce that check against the real proxy with a long `script_exec`" | The UAT path from Claude Code goes through `mcp_cache_proxy.py`, which drops `_meta` (`:310-322`) and relays no progress. | Gap. Decided: 14.5 also makes the relay forward `_meta.progressToken` and relay `notifications/progress` (test tooling, `scripts/automation/`). |
| B6 | 14.3 | "Dockerfile pins `FREECAD_VERSION=1.1.4` (update the SHA256 too)" | Correct (`Dockerfile:62-65`). Not named: `FREECAD_APPIMAGE` has `-py311` (spine: 26.3 asset is `FreeCAD_26.3-Linux-x86_64.AppImage`); Qt AT-SPI rebuild pinned to Qt 6.8.3 (`:15-17`, `:87-88`) must match the 26.3 AppImage Qt; `requirements-site.txt` hashes must match its Python; `v1-1` user-data paths in 10+ files (context file); 26.3 lexer unit list; 83 infc failures on 26.3. | Line correct; scope wider. |
| B7 | 14.1 | "Prove restore still works via the snapshot path (forced rollback)" | Lead from the discarded host 26.3 run (unverified): 8 forced-snapshot tests got `rolled_back_verified`, not the snapshot, so on 26.3 the abort may restore what the plants expect to stay broken. | Builder checks this in the container (on 26.3 after 14.3); if true, builds a plant that defeats the 26.3 abort. Supports O6 (a). |
| B8 | 14.8 | "4 steps about 3.2 s vs 39.2 s as 4 calls" | Experiment 3 measured four sketches in one `script_exec` bracket, which has no gate fingerprint, snapshot or post-verify. The batch pays them once. | Plausible ≥ 5×; 3.2 s is a floor, not the batch target. |
| B9 | 14.8 | (`mcp-tools-design.md` §3.10) | "Run budget = sum of its steps' catalog budgets" and, in the Confirm paragraph, "The run budget is catalog-fixed, as for every typed tool". Read together: no `timeout_s` input; budget derived from catalog values. 14.4's budget function must take `params`. | Wording tension; no conflict in behaviour. |
| B10 | 14.10 | AD-24 host "the headless worker on the CI leg" | No push allowed (status file: "No push; remote origin is not touched"). | Q2. |
| B11 | 14.10 | committed fixture with a Link and a Body | 0 of 75 committed `.FCStd` under `benchmarks/` and `tests/` holds an `App::Link`. | New fixture + AD-16 manifest in 14.10. |
| B12 | 14.6 | "`export_*` and `view_fit_viewport` are mutating, so false" | Matches code: 37 mutating, 19 not. `query_screenshot` is `mutating=False` but writes a PNG into the session workdir; AD-37 excludes only files the operator asked for. | Matches. Note only. |
| B13 | 14.1, 14.4, 14.6, 14.9 | other cited facts | §1.2.1 values, AD-27 defaults (60 s, 5 s ticks, + 5 s margin), §3.11 shape: all match. | OK |

## 7. Sprint status (proposed, not written)

Proposed insert in `_bmad-output/implementation-artifacts/sprint-status.yaml`, after `epic-13-retrospective: done` in `development_status`:

```yaml
  epic-14: backlog
  14-1-rollback-snapshot-binary-brep-low-compression: backlog
  14-2-fingerprint-cache-reuses-app-link-entries: backlog
  14-3-move-ci-canary-uat-container-and-addon-to-freecad-26-3: backlog
  14-4-queue-limit-bridge-busy-and-per-call-run-budgets: backlog
  14-5-progress-notifications-while-queued-or-running: backlog
  14-6-readonlyhint-from-catalog-mutating-flag: backlog
  14-7-recompute-false-unverified-set-and-automatic-close: backlog
  14-8-document-batch-tool: backlog
  14-9-feature-freeze-and-feature-unfreeze: backlog
  14-10-bridge-overhead-budget-leg: backlog
  epic-14-retrospective: optional
```

Proposed SEQUENCING RULES comment line (after the Epic 13 line):

```yaml
# - Epic 14 (SPEC-gui-responsiveness) cuts bridge overhead and lost calls. Order (decision 9 in
#   epic-14-decisions.md): 14.3 first, then 14.1, 14.2, 14.4..14.10 (plan: plan-epic-14.md).
#   3 before every other Story (UAT, fixtures and timing on 26.3); 1 -> 2 (timing); 4 -> 5;
#   4 -> 8; 7 -> 8; 7 -> 9; 1, 2 -> 10. 5 and 6 both edit adapters/mcp_server.py: one at a time.
#   Opens no gate, reopens no epic.
```

## 8. Open questions for the user

**Q1. CAP-1 target 9.3 s needs a non-goal.** The research 9.3 s included skipping mass properties (1b), which the SPEC lists as a non-goal and AD-6 forbids. Stories 14.1 + 14.2 alone should give about 11.4 s.

- (a) Keep the stories. Measure in the container after 14.2. Record the measured ratio as the CAP-1 result and amend CAP-1 from an absolute 9.3 s to a ratio (research: 24.6 s → ≈ 11.4 s without 1b, about 2.2× faster). **Recommended.** No spine change; the gap is the price of keeping mass properties in every entry. Note: with no host FreeCAD, an absolute 26.3 number is NOT RUN in any case (container is Rosetta).
- (b) Add lazy mass properties: change AD-6 and drop the non-goal. More gain, more proof risk (research 1b: "needs design care").
- (c) Keep 9.3 s as a hard target: 14.2 will report "target missed".

**Q2. CI-only success lines.** 14.3 ("Blocking CI ... on `freecad=26.3`") and 14.10 (budget fixed on "the headless worker on the CI leg") need a GitHub Actions run. The environment forbids a push.

- (a) Allow a push of the Epic 14 branch to `origin` (no merge, no PR) once for 14.3 and once for 14.10, to read the CI result. **Recommended.** It is the only way to prove these two lines.
- (b) No push. Mark both lines NOT RUN; 14.10 fixes the budget basis on the container headless H1 host and the design doc §3.3 `host` changes to match.
- (c) Install micromamba on the host and emulate the CI leg on macOS arm64. Not the Linux CI host, so it proves the pins resolve, not the CI result.

**Q3. AD-5 close and `verify_recompute`; `readOnlyHint` of verify tools.** `verify_recompute` recomputes outside `run_mutation` (`usecases/verify.py:536`) but AD-5 does not list it for the close. After 14.7, `verify_sketch` (and `verify_recompute` if added) commits a `close unverified` transaction, yet AD-37 marks it `readOnlyHint: true`.

- (a) Add `verify_recompute` to the AD-5 close list. Keep `readOnlyHint: true` for both: the close only verifies edits the agent already committed and adds no intent; the queue still serializes calls. Record this as a note in AD-37. **Recommended.**
- (b) Add `verify_recompute` to the close list and mark both tools `mutating=True` (`readOnlyHint: false`). Clients then never run them side by side, and a timeout marks the document suspect.
- (c) Leave the spine as is: `verify_recompute` recomputes the unverified objects with no close, so a later rollback proof can fail (the reason AD-5 adds the close).

## Appendix A. External failures at e8aac7ea (host macOS)

```
FAILED tests/external/test_fcb_cua_wrapper.py (13 tests; mapfile missing in bash 3.2)
FAILED tests/external/test_fcb_py_wrapper.py::test_Should_rewrite_the_repository_prefix_When_arguments_and_variables_hold_it
FAILED tests/external/test_fcb_py_wrapper.py::test_Should_rewrite_a_path_below_the_root_When_project_root_has_a_trailing_slash
FAILED tests/external/test_parameters_contract.py::test_Should_list_every_ascii_unit_and_constant_of_the_lexer_When_checking_reserved_names
FAILED tests/external/test_rpc_client.py::test_Should_find_the_versioned_freecad_dir_When_no_appdata_variable_is_set
FAILED tests/external/test_uat_runner_container.py::test_Should_find_the_server_by_its_executable_When_the_late_session_script_polls_the_process
```
