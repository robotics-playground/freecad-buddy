---
workflowType: 'research'
research_type: 'technical'
research_topic: 'FreeCAD GUI freeze and slow MCP calls under freecad-buddy'
research_goals: 'Find the root cause of FreeCAD freezing while an agent drives it through freecad-buddy. Propose ranked solutions that make MCP calls faster and keep the FreeCAD window responsive.'
user_name: 'TanNT'
date: '2026-12-09'
web_research_enabled: true
source_verification: true
inputDocuments:
  - Claude Code session logs, 3d-printer-ender2v2 project, 2026-11-25 to 2026-12-09
  - '<FreeCAD user data>/freecad-buddy/audit.jsonl and addon.log (host, FreeCAD 1.1.4)'
  - docs/references/FreeCAD (main, 4fc66f7, 2026-12-08)
---

# FreeCAD GUI freeze and slow MCP calls

**Date:** 2026-12-09
**Decision this serves:** which changes to build so agent sessions run faster and the FreeCAD window does not freeze.

## Summary

- Agent sessions spent **6.4 h** in 880 freecad-buddy tool calls in two weeks.
- On FreeCAD 26.3, one `sketch_create` (an empty sketch) takes **18.9 s**. The bridge's own safety work is **65 %** of that: fingerprint 8.1 s, rollback snapshot 4.1 s. FreeCAD recompute is 6.5 s.
- All bridge work runs on the FreeCAD main (Qt) thread. While it runs, the window cannot react.
- FreeCAD 26.3 has fine-grained recompute and an async (worker-thread) recompute. Fine-grained recompute works: 32 s became 4.3 s for an unrelated parameter change. Async recompute does **not** stop the freeze, because the worker holds the Python GIL and the main thread waits for it in `PythonCommand::isActive`.
- More CPU cores and the GPU do not help. A Python worker thread does not help. A separate process does help, for heavy shapes.
- Recommendation: build solutions 1, 2, 6 first (small, measured). Then 3, 4, 5. Report solution 10 upstream.

## Terms

| Term | Meaning here |
|------|--------------|
| Main thread | The Qt GUI thread of FreeCAD. The bridge runs every tool on it through `QtMainThreadExecutor`. |
| GIL | Python global interpreter lock. Only one thread runs Python at a time. |
| Fingerprint | `usecases/fingerprint.py`: SHA-256 over each object's serialized shape plus mass properties. Taken before and after each mutation. |
| Rollback snapshot | `document.saveCopy(...)` written by `run_mutation` before each mutation, so a failed edit can be restored. |
| Fine-grained recompute | FreeCAD 26.3: a VarSet change recomputes only the objects that read the changed property. Parameter `BaseApp/Preferences/General/FineGrainedRecompute`, default true. |
| Async recompute | FreeCAD 26.3: `Std_Refresh` queues the recompute to a worker thread. Parameter `BaseApp/Preferences/Document/EnableAsyncRecompute`, default true. No Python API. |

## Evidence

### E1. Session logs (Claude Code JSONL, 2026-11-25 to 2026-12-09)

880 freecad-buddy calls, 6.4 h of wall time inside tool calls.

| Bucket | Calls | Total time |
|--------|-------|------------|
| < 2 s | 317 | 3 min |
| 2–10 s | 147 | 14 min |
| 10–30 s | 204 | 61 min |
| 30–120 s | 173 | 2.4 h |
| 120–600 s | 37 | 2.1 h |
| > 600 s | 2 | 33 min |

Terminal status counts: `OK` 677, `TIMEOUT` 55, `INVALID_INPUT` 31 (16 are "document-suspect" refusals after a timeout), `SPEC_FAILED` 8, `RECOMPUTE_ERROR` 7, `WORKER_CRASHED` 5.

Claude Code client effects seen in the logs:

- `MCP tool ... is still running after 120s. It was moved to the background` (about 20 calls).
- `MCP server ... sent no response or progress for N s; aborting` (1 call, `feature_set_expression`, 940 s).
- Parallel tool calls queue in the single main thread. Example: 12 parallel `sketch_create`/`sketch_add_geometry` calls at 2026-12-03 06:35 finished one by one over 470 s.

### E2. Per-call time split (logs joined with `audit.jsonl`, 636 calls)

`wait` = tool call sent until the audit `before` line. `inside` = audit `before` until `after`.

| Tool | n | wait (median) | inside (median) |
|------|---|---------------|-----------------|
| `script_exec` | 207 | 0.2 s | 7.8 s |
| `feature_set_expression` | 73 | 5.0 s | 10.7 s |
| `sketch_create` | 48 | 6.6 s | 11.0 s |
| `sketch_add_geometry` | 47 | 4.2 s | 11.0 s |
| `feature_datum` | 21 | 4.1 s | 9.6 s |
| `feature_pocket` | 18 | 4.2 s | 10.7 s |
| `feature_parameters_define` | 16 | 4.2 s | 50.2 s |
| `feature_fillet` | 11 | 4.1 s | 41.3 s |

Sum over all 636 calls: wait 6,010 s (1.7 h), inside 9,882 s (2.7 h). The constant ~4.1 s wait on mutating tools matches the gate fingerprint (E4).

### E3. Profile of one real mutation (bridge code, FreeCAD 26.3, headless)

`sketches.sketch_create(registry, plane="XY", body="merger_head")` on a copy of `sherpa-pico-sensor.FCStd`, measured with `cProfile`, second run (warm):

| Step | Self time | Owner |
|------|-----------|-------|
| `fingerprint._solid_mass_properties` + `_massprops` | 7.2 s | bridge |
| `App.Document.recompute` | 6.5 s | FreeCAD |
| `App.Document.saveCopy` | 4.1 s | bridge |
| `Part.Shape.exportBinary` (fingerprint) | 0.9 s | bridge |
| **Total** | **18.9 s** | |

### E4. Bridge step costs on the same document (copy, isolated `FREECAD_USER_HOME`)

| Step | FreeCAD 1.1.4 | FreeCAD 26.3 | Variant tested |
|------|---------------|--------------|----------------|
| `fingerprint(fresh=True)` | 12.5 s | 13.0 s | — |
| `fingerprint()` cached, nothing changed | 4.1–4.7 s | 3.8 s | Links skipped: 0.00 s |
| `saveCopy`, `CompressionLevel` default 7 | 7.4 s | 4.7 s | — |
| `saveCopy`, level 3 | 3.9 s | — | — |
| `saveCopy`, `SaveBinaryBrep=true` | 1.9 s | 1.9 s | file 44 MB instead of 57 MB |

The cache misses come from three `App::Link` objects. Their `Shape` getter returns a new transformed shape on every read, so `isEqual` against the cached shape is always false: `print_core_with_deck` (90,839 faces), `print_sensor_option1`, `print_sensor_option2`.

### E5. Recompute after one VarSet change

| Case | FreeCAD 1.1.4 | FreeCAD 26.3 |
|------|---------------|--------------|
| `sensor_parameters.touch()` | 32.4 s (89 of 123 objects) | 4.2 s |
| Real change of `bend_radius` (not read by the heavy fuse) | — | 4.3 s, fuse not rebuilt |
| Real change of `axis_minus_x` (read by `core_fins`, input of the fuse) | — | 27.0 s, fuse rebuilt |

The heavy object is `sherpa_core_with_deck` (`Part::Fuse`, inputs `sherpa_core_print_stl` and `core_fins`): 17–20 s for each rebuild on both versions.

### E6. Window responsiveness (FreeCAD 26.3 GUI, measured from outside)

An external probe asked macOS Accessibility for a FreeCAD menu item every 0.5 s. Idle reply time: 0.16 s.

| Recompute path | Window state during the fuse rebuild |
|----------------|--------------------------------------|
| `doc.recompute()` on the main thread (what the bridge does) | No reply for 33 s |
| `Gui.runCommand("Std_Refresh")` (async worker), no Python running | No reply for about 19 s |
| Same, with `NoneWorkbench` active | No reply for about 19 s |
| Hide heavy objects (`Visibility=False`) | No change: recompute 37.8 s visible, 45.4 s hidden |

`sample <pid>` during the async freeze, main thread:

```
Gui::MainWindow::_updateActions()
  Gui::CommandManager::testActive()
    Gui::Command::testActive()
      Gui::PythonCommand::isActive()
        PyGILState_Ensure -> take_gil -> _pthread_cond_wait
```

Worker threads at the same time: `BOPAlgo_WireSplitter`, `BOPAlgo_BuilderFace`, `BOPAlgo_PaveFiller` (the OCCT boolean).

### E7. FreeCAD source (main, 4fc66f7, 2026-12-08)

- `src/App/Document.cpp` `Document::recompute`: `Base::PyGILStateLocker locker;` for the full recompute. Comment: "Keep the GIL for the full recompute so async recompute still serializes Python execution".
- `src/Gui/Command.cpp:1560` `PythonCommand::isActive`: takes `Base::PyGILStateLocker lock;` with no check for a running recompute.
- `src/Gui/CommandDoc.cpp` `StdCmdRefresh::activated`: the only caller of `queueRecomputeRequest`. `src/App/ApplicationPy.cpp` has no binding for it.
- `src/Mod/Part/App`: no `Py_BEGIN_ALLOW_THREADS` or `PyGILStateRelease` around OCCT calls. A Python thread that calls `shape.fuse()` keeps the GIL.
- `src/Mod/Part/App/FCBRepAlgoAPI_BooleanOperation.cpp`: `SetRunParallel(Standard_True)` is hard-coded. Measured CPU during the fuse: 143 % average, 749 % peak, on 10 cores. Most of the boolean runs on one core.
- `src/Doc/AsyncRecompute.dox`: "The GIL is kept for the duration of document recompute so Python execution stays serialized".

### E8. Transfer cost for an out-of-process result

`sherpa_core_with_deck.Shape` (90,839 faces): `exportBinary` 0.41 s, 34 MB, `importBinary` 0.33 s, assign to a `Part::Feature` 0.00 s. Compute time of the same shape: 17–20 s.

## Root cause

1. **The bridge does heavy safety work on the main thread for every mutation.** It computes the fingerprint (mass properties of every changed shape, and of every `App::Link` on every call, because of the cache miss in E4). It also writes a full `saveCopy` snapshot. On FreeCAD 26.3 this is 12.3 s of the 18.9 s `sketch_create` (E3).
2. **FreeCAD recompute runs on the main thread and holds the GIL.** On 1.1.4 one parameter change recomputes most of the document (E5). On 26.3 fine-grained recompute removes most of that, but a rebuild of a heavy boolean is still one long OCCT call.
3. **FreeCAD 26.3 async recompute cannot keep the window free.** The worker holds the GIL, and the GUI's periodic action update needs the GIL for every Python command (E6, E7). No GitHub issue or PR covers this as of 2026-12-09. The GIL hold is on purpose (PR #21292, author comment 2025-08-31).
4. **The client makes the waits longer.** Calls queue behind each other, Claude Code moves calls past 120 s to the background, and `script_exec` times out at 30 s. A timeout marks the document "suspect", which costs more round trips (E1).

## Ruled out

| Idea | Why it does not help | Evidence |
|------|---------------------|----------|
| More CPU cores | OCCT parallel mode is already on and the fuse uses about 1.4 cores on average | E7 |
| GPU | FreeCAD uses the GPU only to draw the 3D view; hiding the shapes did not reduce the time | E6 |
| Python worker thread for geometry | Part bindings never release the GIL, so the main thread still blocks | E7 |
| Free-threaded Python, sub-interpreters | "free-threading Python is still in research" (Qt for Python 6.12 release post, 2026-10-09). FreeCAD bindings are not isolated for sub-interpreters | [S8], [S9] |
| Refine (`removeSplitter`) on the STL shape | 334 s, faces 92,898 to 87,686, fuse time unchanged | measured |

## Solutions

Ranked by measured gain per unit of effort. "Gain" is per mutation unless stated.

### 1. Lighter fingerprint

- **What:** compute mass properties only when a rollback proof needs them, not on every call. Use shape identity (`isEqual`, `hashCode`) for "unchanged". For an `App::Link`, cache the entry on the linked object's cached entry plus the link placement and scale, so an unchanged link costs nothing.
- **Evidence:** E3 (7.2 s mass properties), E4 (Links skipped: 3.8 s to 0.00 s), E2 (4.1 s wait on every mutating tool).
- **Gain:** about 8 s.
- **Effort:** small. `src/freecad_buddy/usecases/fingerprint.py`.
- **Risk:** rollback proofs (`transaction._prove_rollback`) must keep the same strength. Mass properties stay in the proof path. Needs ADR review against AD-5 (fingerprint oracle).

### 2. Cheaper rollback snapshot

- **What:** try `abortTransaction` plus a fresh fingerprint first. Write the full snapshot only when that proof fails, or write it with `SaveBinaryBrep=true` and a low `CompressionLevel`, set only around the snapshot call and restored after.
- **Evidence:** E4 (4.7–7.4 s now, 1.9 s with binary BRep). FreeCAD's own recovery snapshot binding `writeRecoverySnapshotToTransientDir` defaults to `save_binary_brep=True` [S5].
- **Gain:** 2–7 s.
- **Effort:** small. `src/freecad_buddy/usecases/transaction.py` (`run_mutation`, `temp_snapshot_path`).
- **Risk:** the snapshot is the fallback when abort cannot restore state. Order "abort first, snapshot only on demand" means the snapshot must be taken before the op. Option A keeps the snapshot and makes it faster; option B needs a design change in AD-5.

### 3. Batch tool

- **What:** one tool call carries a list of operations (for example sketch, geometry, constraints, pad). It opens one transaction, writes one snapshot, recomputes once and fingerprints once.
- **Evidence:** E1 (12 parallel calls each paid the full overhead). Onshape `updateFeatures` updates many features in one request [S6].
- **Gain:** overhead is paid once instead of N times. For N = 4, about 3 × 12 s.
- **Effort:** medium. New tool in `hosts/tool_catalog.py` and a use case that composes existing ops.
- **Risk:** one failing step fails the batch. The result must say which step failed.

### 4. Recompute once in a chain

- **What:** a mutating tool accepts `recompute: false` (as `script_exec` does today). The agent chains edits and recomputes in the last step.
- **Evidence:** E3 (6.5 s recompute for an empty sketch).
- **Gain:** up to 6 s for each chained step.
- **Effort:** small for the flag. `post_verify` must skip shape checks on objects that are still touched.
- **Risk:** verification of intermediate steps is weaker. The final step must verify all touched objects.

### 5. Reads never wait behind writes

- **What:** after each mutation, store a read snapshot (tree summary, parameters, placements, bounding boxes) in the MCP proxy process. Serve `query_*` calls from it there. A thread inside FreeCAD cannot do this, because the recompute holds the GIL. Add the MCP annotation `readOnlyHint: true` to read tools, so Claude Code runs them in parallel.
- **Evidence:** E2 (1.7 h wait). Claude Code docs: tools with `readOnlyHint: true` "run in parallel with other read-only calls" [S3]. No tool has annotations today.
- **Gain:** query calls drop to near 0 s and stop blocking the window.
- **Effort:** medium. `adapters/rpc_listener.py`, `hosts/tool_catalog.py`, `adapters/mcp_server.py`.
- **Risk:** a stale cache. The snapshot must carry the fingerprint digest of its document state.

### 6. Stop lost work

- **What:**
  - The proxy sends MCP progress notifications while a call waits or runs (the proxy is a separate process, so it can tick while FreeCAD is busy).
  - Set a per-server `timeout` in the plugin MCP config.
  - Use separate queue-wait and run budgets, and reject new calls fast while the main thread is stuck (the neka-nat/freecad-mcp `gui_dispatch.py` pattern [S7]).
  - Make the `script_exec` timeout (30 s today) longer and configurable.
- **Evidence:** E1 (55 `TIMEOUT`, 16 document-suspect refusals, 120 s auto-background). Progress resets the Claude Code idle timer; `CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS` sets the 120 s threshold [S3], [S4]. `report_progress` sends nothing unless the client sent a `progressToken` [S10].
- **Gain:** fewer retries, fewer repeated reads, no lost results.
- **Effort:** small. `hosts/gui_external/`, `hosts/tool_catalog.py` (`SCRIPT_EXEC_SPEC`).
- **Risk:** low. Verify that Claude Code sends a `progressToken`.

### 7. Run on FreeCAD 26.3 with fine-grained recompute

- **What:** use FreeCAD 26.3 or later and keep `FineGrainedRecompute` on (default).
- **Evidence:** E5 (32 s to 4.3 s for a parameter that the heavy objects do not read).
- **Gain:** large when a change touches only part of the model.
- **Effort:** done on the host. The UAT container still uses FreeCAD 1.1.4 and needs a version decision.
- **Risk:** behaviour changes across versions. Run the UAT suite on 26.3 before you make it the supported version.

### 8. Separate worker process for heavy shapes

- **What:** a headless FreeCAD process (the existing H1 host model) computes a heavy, fixed shape. The GUI imports the binary BRep into a `Part::Feature`.
- **Evidence:** E8 (0.74 s transfer instead of 17–20 s compute). KiCad uses a separate headless process (`kicad-cli`) for heavy export work [S11].
- **Gain:** the window freezes for under 1 s instead of 20 s, for these shapes.
- **Effort:** large.
- **Risk:** it fits only shapes that are not live parametric features. It changes the modelling workflow.

### 9. Async recompute with a non-blocking bridge

- **What:** the bridge triggers the 26.3 worker recompute and returns to the Qt event loop. It finishes the mutation (verify, commit, fingerprint) in a completion callback.
- **Evidence:** E6 (`Std_Refresh` returns in 0.0 s).
- **Gain:** the window stays free, but only after solution 10. Today the GIL stall (E6) removes the benefit.
- **Effort:** medium to large. `run_mutation` becomes a staged state machine. `Std_Refresh` opens its own "Recompute" transaction, which conflicts with the bridge transaction.
- **Risk:** depends on upstream work (PR #29757, open).

### 10. Fix FreeCAD upstream

- **What:** file an issue and offer a patch:
  - `PythonCommand::isActive` must not block while a recompute holds the GIL. Skip the test or return the last result.
  - Add a Python binding for `queueRecomputeRequest` with a completion callback.
- **Evidence:** E6 stack trace, E7 source lines. The GIL hold is on purpose [S1]. Related open work: PR #29757 (async recompute stack), PR #32509 (async previews), FEP-0002 [S2].
- **Gain:** the only real fix for "window frozen during a long recompute", for every FreeCAD user.
- **Effort:** medium, plus review time upstream.
- **Risk:** the outcome depends on FreeCAD maintainers. Posting is outward-facing and needs operator approval.

## Experiment results

Each solution was tested as a prototype (monkeypatch or stand-alone script). No repository code was changed. Setup: FreeCAD 26.3, a copy of `sherpa-pico-sensor.FCStd`, isolated `FREECAD_USER_HOME`.

| # | Verdict | Measurement |
|---|---------|-------------|
| 1a | **Works** | Link-aware fingerprint cache: `sketch_create` 24.6 s to 15.3 s (warm average of 2). Cached fingerprint 3.8 s to 0.00 s. Correctness: moving a Link changes the digest, moving it back restores it. |
| 1b | **Works, needs design care** | Mass properties skipped: 15.3 s to 13.2 s. The abort proof compares mass properties, so they must be computed on demand from the cached shapes, not dropped. |
| 2 | **Works** | Snapshot with `SaveBinaryBrep=true`, level 1: 13.2 s to 9.3 s. Real use (`audit.jsonl`, 293 mutations): 286 needed no rollback, 7 rolled back by abort alone (`rolled_back_verified`), 0 used the snapshot. Forced failures (pad of an open profile, pocket that misses the body) also proved rollback by abort alone. |
| 1+2 | **Works** | All three prototypes together: `sketch_create` 24.6 s to 9.3 s (−62 %). |
| 3 | **Works** | 4 sketches in one bracket (`script_exec`): 3.2 s. 4 separate `sketch_create` calls: 39.2 s. |
| 4 | **Works** | 4 edits with one recompute at the end: 3.0 s. Recompute after each edit: 11.3 s. |
| 5 | **Works only with the cache in the proxy process** | A Python thread inside FreeCAD stays frozen during a recompute (22–29 s), because the recompute holds the GIL. The proxy is a separate process and is not blocked. |
| 6 | **Works** | Claude Code sends `progressToken` (seen: `{"progressToken": 4, "claudecode/toolUseId": ...}`). Without progress, a 40 s call was aborted at 30 s ("sent no response or progress for 30s"). With progress every 1 s, the same call finished. The idle limit did not go below 30 s. |
| 7 | **Works** | Unrelated parameter change: 32 s (1.1.4) to 4.3 s (26.3). |
| 8 | **Works** | Worker `freecadcmd` process computed the 90,839-face fuse in about 8 s while the window answered. The window froze 4 s only while the result was imported and drawn. |
| 9 | **Does not work today** | Async `Std_Refresh`: window frozen 27 s. Stopping the main window `QTimer`s from Python: still frozen 30 s; FreeCAD starts the action timer again and the stack stays at `_updateActions -> PythonCommand::isActive -> take_gil`. |
| 10 | **Target confirmed, not built** | Every freeze sample during async recompute stops at `PythonCommand::isActive` taking the GIL. The fix needs a FreeCAD change. |

## Recommended order

| Step | Solutions | Expected result |
|------|-----------|-----------------|
| 1 | 1, 2, 6 | `sketch_create` 24.6 s to 9.3 s on 26.3 (prototype, headless). No lost results. |
| 2 | 3, 4, 5 | Fewer calls, shorter chains, queries free. |
| 3 | 7 | Decide the supported FreeCAD version, then move the UAT container. |
| 4 | 8 | Only if long single freezes still hurt after steps 1–3. |
| Parked | 9, 10 | Kept as a possibility. Solution 9 depends on solution 10. |

## Expected total gain (solutions 1–8)

The measured savings were applied to each of the 880 logged calls (2026-11-25 to 2026-12-09):

- Solutions 1 and 2: `min(15 s, 62 %)` of each mutating call.
- Solution 1: up to 6.2 s of each `script_exec` and `query_screenshot` call.
- Solution 7: 30 % (conservative) or 87 % (optimistic) of the remaining recompute of VarSet-driven tools.
- Solutions 3 and 4: 4 s (conservative) or 8.5 s (optimistic) for a mutation that follows another mutation on the same document within 60 s.

| Measure | Today | Conservative | Optimistic |
|---------|-------|--------------|------------|
| Sum of call durations | 6.4 h | 4.8 h (−25 %) | 4.1 h (−35 %) |
| Clock time waiting on FreeCAD (overlaps merged) | 4.1 h | about 3.1 h | about 2.7 h |
| Speed-up over the whole workload | 1.0× | 1.3× | 1.5× |
| Typical small mutation (`sketch_create`, E3) | 24.6 s | 9.3 s | about 3 s when batched |

What the estimate leaves out:

- Solution 5 makes reads instant, but reads are already fast (median `query_tree_summary` 0.3 s). Its value is that reads do not wait behind edits.
- Solution 6 removes the cost of 80 calls that timed out or were moved to the background (2.1 h of call time). The extra recovery calls the agent made cannot be counted from the logs.
- Solution 8 does not cut total time. It moves the compute of fixed heavy shapes off the main thread, so it cuts freeze time only.
- `export_stl`, `document_save`, `verify_*` and heavy recomputes are not changed by solutions 1–8. They are why the workload gain (25–35 %) is lower than the per-call gain (62 %).

Each step needs a design agreement before code (`CLAUDE.md` section 6). Solutions 1 and 2 touch AD-5.

## How to measure again

All measurements used copies of the document and an isolated FreeCAD profile, so the operator's files and settings stay unchanged:

```bash
FREECAD_USER_HOME=<scratch>/fchome /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd <bench>.py
```

- Phase costs: time `fingerprint(doc)`, `fingerprint(doc, fresh=True)`, `doc.saveCopy(path)` with and without `SaveBinaryBrep`, and `doc.recompute()` after a VarSet change.
- Mutation profile: `cProfile` around `sketches.sketch_create(registry, ...)` with `confirm.set_auto_approve(True)`.
- Window freeze: run the GUI with a macro that starts the recompute. Poll from outside with `osascript -e 'tell application "System Events" to get name of menu bar item 2 of menu bar 1 of (first process whose name is "FreeCAD")'`. Use `sample <pid> 4` for the main thread stack.

## Sources

| # | Source | Publisher | Date | Accessed |
|---|--------|-----------|------|----------|
| S1 | https://github.com/FreeCAD/FreeCAD/pull/21292 (comment thread) | FreeCAD / GitHub | 2025-08-31, merged 2026-04-17 | 2026-12-09 |
| S2 | https://github.com/FreeCAD/FreeCAD/pull/29757, https://github.com/FreeCAD/FreeCAD/pull/32509, https://github.com/FreeCAD/FreeCAD-Enhancement-Proposals/pull/14 | FreeCAD / GitHub | 2026-09 | 2026-12-09 |
| S3 | https://code.claude.com/docs/en/mcp | Anthropic | n.d. | 2026-12-09 |
| S4 | https://code.claude.com/docs/en/env-vars | Anthropic | n.d. | 2026-12-09 |
| S5 | `src/App/ApplicationPy.cpp`, `src/App/Document.cpp` (main) | FreeCAD | 2026-12-08 | 2026-12-09 |
| S6 | https://onshape-public.github.io/java-client/com/onshape/api/requests/PartStudiosUpdateFeaturesRequest.html | Onshape | n.d. | 2026-12-09 |
| S7 | https://raw.githubusercontent.com/neka-nat/freecad-mcp/main/addon/FreeCADMCP/rpc_server/gui_dispatch.py | neka-nat | main | 2026-12-09 |
| S8 | https://qt.io/blog/qt-for-python-release-6.12-is-here | Qt Group | 2026-10-09 | 2026-12-09 |
| S9 | https://docs.python.org/3.14/library/concurrent.interpreters.html | PSF | 3.14 | 2026-12-09 |
| S10 | https://github.com/modelcontextprotocol/python-sdk/blob/v1.x/src/mcp/server/fastmcp/server.py | MCP python-sdk | v1.x | 2026-12-09 |
| S11 | https://docs.kicad.org/kicad-python-main/ | KiCad | n.d. | 2026-12-09 |
| S12 | https://www.freecad.org/news/freecad-26-3-is-out/ | FreeCAD | 2026-12-03 | 2026-12-09 |
| S13 | `src/Doc/AsyncRecompute.dox`, `src/Gui/Command.cpp`, `src/Gui/CommandDoc.cpp` (26.3 tag and main) | FreeCAD | 2026-12 | 2026-12-09 |

## Open questions

- What is the end-to-end gain of solutions 1 and 2 together on the GUI host, through the real MCP path? The prototype result is headless.
- Does PR #29757 change the GIL hold? Read it again before you file solution 10.
