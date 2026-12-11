# Red team 14.6: readOnlyHint from the catalog mutating flag

Diff `6b3055b7...6b175607`. Export of `6b175607` in the scratchpad, host uv env, `PYTHONPATH=<export>/src`. No FreeCAD, no container.
Known items from `build-14-6.md` (decision 4, Edge 1-3, stale relay cache, `destructiveHint`) are not reported again.

## Reproductions run

Script `repro_14_6.py` (scratchpad, removed after the run). It builds both production stacks with a fake RPC client and lists tools over a real MCP in-memory client session, then serializes the result to JSON:

- headless front: `build_proxy_registry` + `build_server` (as `hosts/headless/entry.py:191-195`)
- GUI proxy: `build_proxy_registry` + `build_proxy_server` (as `hosts/gui_external/entry.py:168`)
- relay: the real `Upstream.list_tools` (`scripts/automation/mcp_cache_proxy.py:273-288`) over a client session to the GUI server, then `CacheProxy.refresh_once`, then a new `CacheProxy` that serves from the cache file only

Output:

```
A headless wire == catalog: True 56 19
A gui wire == catalog: True 56 19
B relay cache hints == catalog: True
B relay served (cold, from cache) == catalog: True
B relay tool objects identical to upstream: True
C stale cache: tools without hint: 56
D benchmark offline registry hints that disagree with catalog: {'document_close': True, 'document_open': True}
```

Also: `tests/external/test_mcp_surface.py`, `test_gui_external_proxy.py`, `test_mcp_cache_proxy.py` in the export: 143 passed.
Live relay cache `.cache/mcp-proxy/freecad-buddy-docker.json` (read only): 56 tools, 56 with `annotations`, 19 with `readOnlyHint: true`.

## Q1 inventory: what each read-only tool writes

All 19 `mutating=False` tools (list from `tool_specs()` + `SCRIPT_EXEC_SPEC` in the export). "Session" = in-process bridge state, not the document, file system, view or operator settings.

| Tool | Writes | Where |
|------|--------|-------|
| `document_list` | session: mints a handle for each GUI-opened document, drops handles of closed documents | `usecases/documents.py:735-741` |
| every read tool with `doc` | session: drops every alias of a document closed outside the bridge | `usecases/documents.py:414-418` |
| every read tool, `OK` answer | session: clears the document-suspect mark | `adapters/mcp_server.py:334-335`, `:367-368` |
| every read tool, GUI host | session: framing verdict cache | `hosts/tool_catalog.py:2103-2113` |
| `query_screenshot` | document (transient): live object `Visibility` and GUI `Modified` changed by `subgraphFromObject`, written back in `finally`; process env var; temp PNG (known) | `adapters/render_probe.py:259`, `:272-275`, `:306-327` |
| `query_capabilities` | hidden temp scratch documents (VarSet / PartDesign / type probes), closed, result `lru_cache`d | `usecases/shim.py:206-213`, `:223`, `:354`, `:376` |
| `verify_export_step` | hidden temp scratch document for `Import.insert`, closed | `usecases/shim.py:771` |
| `verify_export_stl` / `_3mf` | none found (reads the file) | `usecases/exports.py:775` |
| `preview_dry_run` | known Edge 2 (visible copy). Also: temp `.FCStd` via `saveCopy`, audit line, digest LRU `result_projection.remember` | `usecases/preview.py:464`, `:474` |
| `verify_sketch` / `verify_recompute` | document: `recompute`, `purgeTouched`, `close unverified` commit. Decision 4: out of scope | `usecases/verify.py:456-475`, `:565` |
| `verify_shape`, `query_*` (other 10) | none found. Docstrings: "never recomputes", "never mutates" | `usecases/verify.py:299`, `usecases/queries.py:6` |

No read-only tool commits a document change outside decision 4 and known Edge 2. No `export_*`, `view_*`, `document_*` (except `document_list`), `sketch_*`, `feature_*` or `script_exec` tool is flagged read-only.

## Reproduced

### RT-1 — medium (by the rubric) — Q1 — `query_screenshot` writes live document properties during the render

- `adapters/render_probe.py:306-313` (`_LiveState` docstring): "Building the subgraph of a hidden object therefore un-hides it in the human's document and, in the GUI, marks the document modified."
- `adapters/render_probe.py:322-327`: `obj.Visibility = visible` and `self._gui_document.Modified = self._modified` write the values back.
- `adapters/render_probe.py:259`: `os.environ[_SEPARATE_OVERRIDE_ENV] = "1"` stays set for the process life.
- Not in the builder ledger (Edge 3 names only the temp PNG).
- Impact: the net change is zero, the restore runs in `finally`, and the AD-27 queue serializes calls, so no parallel call can see the transient state. Not high for that reason. Suggest: accept, and name it in the AD-37 note together with Edge 3.

### RT-2 — medium (by the rubric) — Q1 — read-only tools write session bookkeeping

- `usecases/documents.py:735-741` (`document_list` adopts GUI documents as new handles), `:417` (`_release` on a stale handle), `adapters/mcp_server.py:334-335` (an `OK` read clears the suspect mark).
- All by design. All idempotent and under the registry lock or the queue. Flipping `document_list` to `mutating=True` would be wrong: a mutating tool is refused while the document is suspect (`mcp_server.py:298`), and only a read clears the mark.
- Suggest: accept; no flag change.

### RT-3 — low — Q2 — benchmark offline registry ignores the catalog flag

- `benchmarks/runner.py:1196-1207` builds `RpcMethod(name=name, handler=...)` for every `READ_ONLY_PROFILE` name with the default `mutating=False`. The catalog has `document_open` and `document_close` as `mutating=True`.
- Repro D: `registered_tools(_offline_profile_registry(), ...)` gives `readOnlyHint: true` for both.
- Not an MCP listing path today: `Actor` uses the registry directly (`benchmarks/runner.py:909`, `:1266`); no `registered_tools`, `build_server` or `list_tools` in `benchmarks/`. It is a second hand-kept source that disagrees with the catalog if anyone serves it.

## Q2 — other listing paths

- Only two `tools/list` handlers in `src/`: `adapters/mcp_server.py:268-270` and `hosts/gui_external/entry.py:63-65`. Both call `registered_tools`, and both registries copy `spec.mutating` (`hosts/rpc_proxy.py:206-214`, `hosts/tool_catalog.py:2232-2241`). Repro A: both equal the catalog on the wire, 56 tools, 19 read-only, 0 without hint.
- Tools registered later: `registered_tools` reads the registry on every call; `build_readonly_profile` re-registers catalog-built methods (`hosts/tool_catalog.py:2287-2290`), so flags hold.
- Relay cache: stale pre-14.6 cache serves 56 tools with no hint (repro C). Known item; MCP default is `readOnlyHint: false`, the safe side.
- Only other gap: RT-3.

## Q3 — relay forwards annotations unchanged

Yes. `model_dump(mode="json", by_alias=True, exclude_none=True)` keeps `readOnlyHint: false` (not `None`). The cache file and a cold relay serve tool objects equal to the upstream's (repro B). An annotation change makes `tools == self._tools` false, so the relay rewrites the cache and sends `tools/list_changed` (`mcp_cache_proxy.py:514-526`).

## Not reproduced

- `query_screenshot` and other `.Shape` readers on a dirty document may trigger a recompute: `usecases/screenshot.py:121-122` says "reading .Shape while fingerprinting re-triggers the failing recompute". Needs FreeCAD (container). Low.
- Whether the `Visibility` write-back in RT-1 adds an undo entry or a `Touched` state in FreeCAD 26.3. Needs FreeCAD. Low.
- Claude Code client behaviour with the hint. Needs a live client. Low.

## Verdict

**PASS.** No wrong `mutating` flag hides a document change (outside decision 4 and known Edge 2). Both servers and the relay publish the hint from the catalog, unchanged. RT-1 and RT-2 are medium only by the rubric wording; both are pre-existing, by design, and need no code change. RT-3 is low.
