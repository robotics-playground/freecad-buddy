# Build 14.6: publish readOnlyHint from the catalog mutating flag

Branch `feat/gui-responsiveness-14-6` from 6b3055b7. Contract: AD-37, CAP-3.

## Change

- `adapters/mcp_server.py` `_tool_for`: `annotations=types.ToolAnnotations(readOnlyHint=not method.mutating)`. Both servers list through `registered_tools`, and `rpc_proxy.py:212` copies `ToolSpec.mutating` into `RpcMethod.mutating`. One place.
- Tests: `tests/external/test_mcp_surface.py` (headless: named tools, catalog equality, new tool both flags), `tests/external/test_gui_external_proxy.py` (GUI proxy: catalog equality, `export_step`, `view_fit_viewport` false, `verify_sketch`, `verify_recompute` true).
- Red before the change (4 failed), green after. Mutation check by the Verification Gap lens: inverted flag, hard-coded list, dropped hint all fail the tests.

## Evidence

| Check | Result |
|-------|--------|
| ruff check + format (3 files) | clean |
| check_imports, check_skill_shape, check_status_vocab, check_provenance, gen_schemas --check | all OK (no schema change) |
| external suite in `git archive` export (01e44b41) | 2227 passed, 15 failed, 6 skipped. All 15 are Appendix A host failures (`test_fcb_cua_wrapper` mapfile, `test_fcb_py_wrapper` x2) |
| Live `tools/list`, container proxy `http://127.0.0.1:18765/mcp` (raw MCP client) | 56 tools: 19 read-only, 37 mutating, 0 without hint |
| Live `tools/list`, headless stdio front (`docker exec`, H1) | 56 tools: 19 read-only, 37 mutating, 0 without hint; same read-only set as proxy |
| `run_mcp_e2e.py` | 29/29 |
| `run_mcp_edge_cases.py` | 14/14 |
| UAT observe-only | image rebuilt, FreeCAD 26.3.0 started (pid 50), screenshot `tests/uat/run/2026-12-10-s14-6-uat/01-gui-after-14-6.png` inspected: normal Part Design window, Start tab with first-run panel, empty tree, no document open. GUI unaffected |

Read-only (19): document_list, preview_dry_run, query_capabilities, query_dependencies, query_interference, query_mass_properties, query_object, query_parameters, query_placement, query_screenshot, query_section, query_sketch_info, query_tree_summary, verify_export_3mf, verify_export_step, verify_export_stl, verify_recompute, verify_shape, verify_sketch.
Mutating (37): all `document_*` except list, `export_*`, `feature_*`, `sketch_*`, `script_exec`, `view_fit_viewport`.

Not verified: wire-level hint through the UAT cache relay (round trip checked by a reviewer in code only); Claude Code client behaviour with the hint.

## Review ledger

| Lens | Finding | Triage |
|------|---------|--------|
| Blind (opus) 1, 2, 4 | `verify_sketch`/`verify_recompute` recompute but are hinted read-only; hint coupled to the audit/quarantine meaning of `mutating`; tests pin it | Rejected: decision 4 (user choice). Coupling is AD-37 by design ("never a second list") |
| Blind 3 | only `readOnlyHint` set; MCP defaults `destructiveHint`/`openWorldHint` true on mutating tools | Deferred: outside AD-37 and CAP-3. Leader to decide |
| Blind 5, 6, 7 | first headless test repeats the code expression; names | Patched: dropped the self-derived equality, renamed sets and test |
| Blind 8 | tests use SDK `request_handlers` | Accepted: same pattern as existing tests |
| Edge 1 | decision 4 reason is inexact: `verify_recompute` rebuilds objects `Touched` by a human or from a file, not only the agent's edits | Report to leader (doc wording) |
| Edge 2 | `preview_dry_run` opens a visible doc via `registry.document_open` (`usecases/documents.py:511`), may drop the active 3D view, yet hinted read-only | Report to leader; pre-existing behaviour, `mutating` flag is catalog fact |
| Edge 3 | `query_screenshot` writes a temp PNG; AD-37 text says a file-writing tool is mutating | Report: suggest AD-37 wording "at a path the caller names" |
| Edge info | no relay test for annotations; stale cache has no annotations (safe default false) | Accepted, no code defect |
| Gap lens | no gap that falsifies the claim; 5 low gaps (wire level covered by E2E here) | Accepted |

No correctness defect found in the code.

## Doc flips for the leader (not edited)

- `design/mcp-tools-design.md:995`: "`readOnlyHint` (AD-37) — planned." now implemented.
- AD-37 / decision 4 wording per Edge 1 and 3.

## Smell check

No smell in the diff. Shotgun Surgery no (one line). Duplicated Code: two headless tests share setup, accepted (different anchors).
