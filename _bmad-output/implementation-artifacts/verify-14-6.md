# Verify 14.6: readOnlyHint = not ToolSpec.mutating

Verifier: claude-opus-5-5, effort medium. Date 2026-12-10.
Head `6b175607f3a1a6a7c1d5ad2189cd54e0ab798cef` (code `01e44b41`), base `6b3055b7`.
Branch `feat/gui-responsiveness-14-6`.

## Verdict

**PASS.** Q1–Q5 pass on own evidence. Q6 passes on builder screenshot (inspected) plus live proxy health. No defect found.

## Change under test

`src/freecad_buddy/adapters/mcp_server.py:107` (only product line changed):

```python
        annotations=types.ToolAnnotations(readOnlyHint=not method.mutating),
```

Both servers list through `registered_tools`: headless `mcp_server.py:270`, GUI proxy `hosts/gui_external/entry.py:65`.

## 1. Gates

Export: `git archive 6b175607 | tar -x -C <scratch>/exp`. Commands ran with
`uv run --project <repo> --no-sync`, `PYTHONPATH=<scratch>/exp/src`.

| Check | Result |
|-------|--------|
| `ruff check .` | All checks passed |
| `ruff format --check` on 3 changed files | 3 files already formatted |
| `ruff format --check .` (whole tree) | 26 would reformat at head; 26 at base `6b3055b7` too. Pre-existing, not 14.6 |
| `check_imports`, `check_skill_shape`, `check_status_vocab`, `check_provenance` | rc 0 each |
| `gen_schemas.py --check` | OK (no schema change) |
| `pytest tests/external -q` | 2227 passed, 15 failed, 6 skipped. Failures: 13 `test_fcb_cua_wrapper.py`, 2 `test_fcb_py_wrapper.py`. All in Appendix A (`plan-epic-14.md`) |
| `run_mcp_e2e.py` (host uv, container H1) | 29/29 |
| `run_mcp_edge_cases.py` | 14/14 |

After the runs: repo `.venv` resolves `freecad_buddy` to `<repo>/src/freecad_buddy/__init__.py`. No `freecad-buddy-workdir/` in repo root. Export `src/` equal to a fresh archive after mutants (only `__pycache__` differs).

## 2. Falsification (mutants in the export only)

Test set: `tests/external/test_mcp_surface.py` + `tests/external/test_gui_external_proxy.py` (107 tests). Clean export: 107 passed.

| Mutant | Edit | Result | Tests red |
|--------|------|--------|-----------|
| Inverted | `readOnlyHint=method.mutating` | 5 failed | headless named, headless catalog, new tool [True], new tool [False], GUI proxy |
| Constant true | `readOnlyHint=True` | 4 failed | headless named, headless catalog, new tool [True], GUI proxy |
| Hard-coded name list | `readOnlyHint=method.name in {19 current read-only names}` | 1 failed | new tool [False] |
| Hint dropped (both) | line removed | 5 failed | all 5 |
| Removed from GUI proxy only | `entry.py:65` strips `annotations` | 1 failed | GUI proxy |
| Removed from headless only | `mcp_server.py:270` strips `annotations` | 2 failed | headless named, headless catalog |

All mutants red. Note: the name-list mutant is caught only by the new-tool test (Q3). The catalog-equality tests cannot catch it, because the list equals today's catalog. That is expected.

## 3. Independent live check (raw MCP client)

Own script (`ClientSession.list_tools`), not the builder's. Catalog from `hosts/tool_catalog.py` `tool_specs()` + `SCRIPT_EXEC_SPEC`; main-tree file equal to head.
Container addon checked first: installed `Mod/FreeCADBuddy/freecad_buddy` equals head `src/` except the 3 known formatter-only files (decision 26: `fingerprint.py`, `bootstrap.py`, `sketches.py`). Managed venv copy has line 107 too.

| Source | Tools | readOnlyHint true | false | no hint | Difference vs catalog |
|--------|-------|-------------------|-------|---------|----------------------|
| Catalog at head | 56 | 19 | 37 | — | — |
| GUI proxy `http://127.0.0.1:18765/mcp` (FreeCAD 26.3, pid 50) | 56 | 19 | 37 | 0 | none |
| Headless H1 stdio (`docker exec ... hosts.main serve --mode inline --transport stdio`) | 56 | 19 | 37 | 0 | none |

Both servers publish identical hints (`same_hints_both_servers: true`).
Read-only set: document_list, preview_dry_run, query_capabilities, query_dependencies, query_interference, query_mass_properties, query_object, query_parameters, query_placement, query_screenshot, query_section, query_sketch_info, query_tree_summary, verify_export_3mf, verify_export_step, verify_export_stl, verify_recompute, verify_shape, verify_sketch.
Mutating: `export_*`, `view_fit_viewport`, `script_exec`, all `document_*` except `document_list`, all `feature_*`, all `sketch_*`.

## AC map

| Q | Evidence | Result |
|---|----------|--------|
| Q1 hint = not mutating, one place | `mcp_server.py:107`; catalog-equality tests on both servers; mutants inverted/constant/dropped red | PASS |
| Q2 both servers same; named tools | live: identical hints, `export_*` and `view_fit_viewport` false, `preview_dry_run`, `verify_sketch`, `verify_recompute` true (decision 4); per-server strip mutants red | PASS |
| Q3 new ToolSpec, no extra code | `test_Should_hint_a_new_tool_by_its_mutating_flag...` [True]/[False]; name-list mutant red | PASS |
| Q4 live counts = catalog | 56 / 19 / 37 on both servers, 0 difference | PASS |
| Q5 no schema/status change, gates green | `gen_schemas --check` OK, status vocab OK, external = Appendix A only, sweeps 29/29 and 14/14 | PASS |
| Q6 GUI unaffected | builder screenshot `tests/uat/run/2026-12-10-s14-6-uat/01-gui-after-14-6.png` inspected: Part Design window, Start tab, first-run panel, empty tree. Live: healthz `freecad_pid 50`, `document_list` OK with 0 documents | PASS (screenshot not re-taken) |

## Not verified

- Hint through the UAT cache relay `scripts/automation/mcp_cache_proxy.py` (the live check went to the container proxy directly).
- How Claude Code uses the hint (parallel reads).
- `destructiveHint` / `openWorldHint` stay at MCP defaults (builder ledger Blind 3, deferred to leader).

## End state

Container `fcb-desktop` up, FreeCAD pid 50, proxy pid 408 (child of 50), 0 open documents. No verifier process left in the container or on the host. No file edited except this report. Nothing committed.
