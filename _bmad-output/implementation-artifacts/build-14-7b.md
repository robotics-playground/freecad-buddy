# Build 14.7b: stale-shape warnings (`stale.unverified`, `stale.frozen`)

Branch `feat/gui-responsiveness-14-7b` from 2c0e4040. Spec `spec-14-7b-stale-shape-warnings.md`. Quality bar `quality-bar-14-7b.md`.

## Change

- `usecases/stale.py` (new): `stale_warnings` (scope = objects + `OutListRecursive`, sorted by Name, one check per id), `attach_stale_warnings`, `add_warnings`, `objects_named`. A cyclic graph or a link into another document adds no dependency.
- `contracts/envelope.py`: `with_stale_text` names the objects in `text`.
- Tools that warn: `verify_shape`, `verify_sketch`, `verify_recompute` (scope = all objects), `export_step/_stl/_3mf` (scope = written objects), `verify_export_step` and the mesh self-read (`verify_export_stl/_3mf` through `assemble_export_verdict`), `query_object`, `query_mass_properties`, `query_section`, `query_interference`.
- No warning: `query_tree_summary`, `query_dependencies`, `query_placement`, `query_sketch_info`, `query_parameters`, `query_capabilities` (read no shape), `query_screenshot` (own dirty check).
- Exports record the warnings taken at write time in their `ExportRegistry` entry (`stale`); `verify_export_*` repeat them.
- `transaction._ResolvedRegistry.reports_stale = False`: the bracket's own grading calls add nothing.
- Warnings sit in `structured_content["warnings"]` (the `ValidationReport.warnings` list for verify tools). `derive_verdict` reads `checks` only; status, verdict and `passed` never change. No contract type changed, schemas drift-clean.

## Evidence

| Check | Result |
|-------|--------|
| ruff (my files) | clean |
| 5 scripts checks (`check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check`) | OK |
| New infc `tests/infc/test_stale_warnings.py` (container, 26.3) | 28 pass; 4 mutants die (bracket flag, export write-time, verify_export, query_section) |
| Full infc, container | 1671 tests, OK (1 skipped) |
| External in an export of HEAD | 2281 passed, 15 failed, 6 skipped. 15 = `test_fcb_cua_wrapper` 13 + `test_fcb_py_wrapper` 2 (host environment, plan Appendix A) |
| `run_mcp_e2e.py` / `run_mcp_edge_cases.py` | 29/29, 14/14 |
| Validators | verify.py and transaction.py hashes changed. Re-scored in the container (copy of the tree under `tests/uat/run/2026-12-11-s14-7b-scorers/`, logs kept): `score_verify_shape.py` 11/11, `score_g2_infc.py` (hashes; run_mutation and verify_sketch `not_scored` as before), `score_g3_replay.py --leg 26.3` 10/10 and 14 controls. Only `validators.yaml` hashes copied back |

## UAT (container, FreeCAD 26.3 GUI, raw client `tests/uat/run/2026-12-11-s14-7b-uat/mcpcall.py`)

Box `BoxA`, deferred `Length` 10 to 30 (`recompute: false`), then:
- `export_step`: `stale.unverified` for `BoxA`, status OK (`chain.txt`).
- `verify_shape`: same warning, verdict OK.
- `verify_export_step`: repeats the warning, verdict OK (`after.txt`).
- `document_recompute`, then `verify_shape`: no warning.
- Screenshot `01-after-warning.png` read: tree shows `BoxA`, no error mark; `verify_state` for the `BoxA` tree item: `satisfied`.
- Frozen via the GUI: NOT RUN (freeze tool is Story 14.9); frozen covered by the `Freeze="1"` fixture in infc.
- Container left running, FreeCAD pid 552, no document open.

## Mismatches with docs (not edited)

1. `data-contracts-design.md` §5.2 and `mcp-tools-design.md:113` say "planned" and name only `verify_*` and `export_*`; the query tools above also warn.
2. Design says warnings for `verify_export_*` cover the objects the call measures; the code repeats the write-time warnings of the written objects (the file keeps the shape it was written from).
3. For `verify_sketch` and `verify_recompute` the close runs first, so `stale.unverified` appears only for a frozen member that stays in the set (AD-5).
4. A frozen object also in error reads as in error and gets no `stale.frozen` (AD-38 detector).

## Review (Blind opus high, Edge opus high, Gap sonnet medium)

Triage in the spec's Review Triage Log. Deferred: anchor-frame object outside the `verify_shape` scope; skills and tool descriptions do not mention the new ids; overhead not measured (14.10).

## Smell check

Long Parameter List: `attach_stale_warnings` has 6 parameters (accepted, one call shape). Duplicated Code: the `[obj.Name ...]` scope idiom is gone with the write-time record. Dead Code: none.
