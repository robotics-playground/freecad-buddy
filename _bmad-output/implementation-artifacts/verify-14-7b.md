# Verify 14.7b: stale-shape warnings (`stale.unverified`, `stale.frozen`)

Verifier: claude-opus-5-5, effort medium. Branch `feat/gui-responsiveness-14-7b`, base 2c0e4040.
Run 1 at 3fe4bc92 (baseline, with GUI UAT). Run 2 at **84c2c3db** (RT-1 fix: own `OutList` walk with a visited set, foreign objects named `<Doc>#<Name>`, `DocumentRegistry.unverified_in`, rounding kept with the stale sentence). Verdict is for 84c2c3db.

## Verdict

**PASS at 84c2c3db.** All gates green. Every falsification mutant turns a test red. Live check of the dependency scope, the unrelated object, the close and the cross-document link: correct. UAT r1 (at 3fe4bc92): 19 PASS, 1 FAIL with cause "test case" (the brief expected a tree mark that FreeCAD 26.3 does not draw). No product defect found. Four low findings below.

## Commands and counts

Host commands run in a `git archive` export with `PYTHONPATH=<export>/src` and `uv run --project <repo> --no-sync`. Container commands run against an export copied to `/tmp/fcb-verify-147b/`.

| Gate | Command | 3fe4bc92 | 84c2c3db |
|------|---------|----------|----------|
| ruff check | `ruff check .` | All checks passed | All checks passed |
| ruff format (story files) | `ruff format --check <files changed since 2c0e4040>` | clean | clean except `tests/uat/run/2026-12-11-s14-7b-uat/mcpcall.py` (F2) |
| scripts | `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | 5 OK | 5 OK |
| external | `pytest tests/external -q` | 2281 passed, 15 failed, 6 skipped | 2285 passed, 15 failed, 6 skipped |
| infc full (container, 26.3) | `/opt/freecad/AppRun freecadcmd -u … -s … <export>/tests/run_tests.py` with private `FREECAD_USER_HOME`, `FREECAD_BUDDY_WORKDIR` | `Ran 1671 tests` `OK (skipped=1)` | `Ran 1674 tests` `OK (skipped=1)`; `ForeignDocumentTest` 3/3 ok |
| e2e sweep | `uv run python scripts/automation/run_mcp_e2e.py` | 29/29, `freecad=26.3.0` | 29/29 |
| edge sweep | `uv run python scripts/automation/run_mcp_edge_cases.py` | 14/14 | 14/14 |

External failures are the known host-environment set (plan Appendix A): `test_fcb_cua_wrapper` 13 + `test_fcb_py_wrapper` 2, the same at both heads.

Image rebuilt at each head (`build_addon.py --release`, `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose … up -d --build`, `fcb-freecad start`). At 84c2c3db the installed addon has `def unverified_in` (`~/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy/freecad_buddy/usecases/documents.py`). FreeCAD pid 560.

## Falsification

Each mutant is one edit in its own copy of the export. "Dies" = at least one test red.

Run 1 (3fe4bc92):

| Mutant | Edit | external | infc (`test_stale_warnings.py`) |
|--------|------|----------|------|
| M1 scope without dependencies | `if closure:` → `if False:` | 1 failed | 3 failed (cut export, cut measure, frozen dependency) |
| M2 frozen check removed | `if shim.is_frozen(...)` → `if False:` | 1 failed | 6 failed |
| M3 unrelated unverified object warned | add every unverified Name to the scope | 9 failed | 3 failed (`…not_in_the_export`, `…unrelated_object`, `…an_unrelated_object_is_unverified`) |
| M4a warning kept after the close | `verify_recompute` takes warnings before `close_unverified` | 0 | 1 failed (`…set_closed_before_the_recompute_verify`) |
| M4b close keeps the set | `clear_unverified` no-op | 0 | 3 failed |
| M5 warning flips verdict | warnings appended to `checks`, verdict and status re-derived | 0 | 4 failed (`…keep_the_verdict…`, `…grade_the_same…`, 2 more) |
| M6 mesh seam drops warnings | `assemble_export_verdict` drops `report["warnings"]` | 5 failed (incl. `test_mcp_surface` stl/3mf proxy and catalog) | 0 (seam is in `adapters/`) |
| M7 one query tool silent | `query_interference` passes `[]` as scope | 0 | 1 failed (`…pair_with_a_deferred_edit…`) |

Run 2 (84c2c3db):

| Mutant | Edit | external | infc |
|--------|------|----------|------|
| N1 foreign-document skip re-added | `if owner is not document: continue` after `seen.add(key)` | 2 failed | 2 failed (`ForeignDocumentTest` frozen + unverified) |
| N2a visited set dropped | `if key in seen:` → `if False:` | hang, killed by `gtimeout 120` (rc 124) | 31 OK (F1) |
| N2b cycle guard broken | walk `OutListRecursive` (raises on a cycle) | 4 failed (incl. `…acyclic_dependencies…on_a_cycle`) | 31 OK (F1) |
| N3 rounding dropped | `_is_generated_text` compares `summary_text` only | 1 failed (`…round_the_text_numbers…`) | n/a (adapter) |
| N4 no closure | `if closure:` → `if False:` | 1 failed | 5 failed |
| N5 frozen check removed | `if shim.is_frozen(obj):` → `if False:` | 1 failed | 7 failed |

All mutants die. N2a and N2b die only in external (fake objects); see F1.

## Live check (`freecad-buddy-docker`, verifier)

At 3fe4bc92, document `V147bLive`: Body with `Profile` (20 x 10), `Pad` 8 mm, `Fillet` r 2 on `Edge1`; unrelated `LoneBox`. `feature_set_parameters Pad Length 12 recompute:false` → `unverified: ["Body","Pad"]`.

| Call | Status / verdict | Warnings |
|------|------------------|----------|
| `export_step [Fillet]` | OK | `stale.unverified` `objects: ["Pad"]`; text `Pad (unverified)` |
| `verify_shape Fillet` (bbox 20,10,8) | OK | same; the measured bbox is the old 8 mm shape, so the warning is true |
| `query_mass_properties Fillet` | OK | same |
| `verify_export_step` | OK | same (write-time record) |
| `query_mass_properties LoneBox`, `verify_shape LoneBox` | OK | none |
| `document_recompute` | OK, `unverified: []` | — |
| `verify_shape Fillet` (bbox 20,10,12), `query_mass_properties`, `export_step` | OK | none |

At 84c2c3db, RT-1: `V147bParts` (`PartBox`) and `V147bAsm` (`BoxLink` = `App::Link` to `PartBox`), both saved under `/tmp/fcb-verify-147b/`. `PartBox Height 25 recompute:false` in the parts document. `query_mass_properties BoxLink` and `verify_shape BoxLink`: OK with `stale.unverified` `objects: ["V147bParts#PartBox"]`. After `document_recompute` of the parts document: no warning. Both documents closed.

## AC map

| Q | Result | Evidence |
|---|--------|----------|
| Q1 tools warn, scope = objects + dependencies | PASS | infc per family (export, verify_export incl. mesh self-read, verify_shape/sketch/recompute, 4 query tools); live export/verify/mass/verify_export naming `Pad` through `Fillet`; M1, M6, M7, N4 die |
| Q2 `stale.frozen`; both ids when both | PASS | infc `Freeze="1"` fixtures (`…frozen…`, `…both_ids…`); M2, N5 die. GUI freeze: NOT RUN (freeze tool is Story 14.9) |
| Q3 no warning for unrelated object, none after close | PASS | live `LoneBox`, live after `document_recompute`; M3, M4a, M4b die |
| Q4 names sorted, existing shape, status/verdict/`passed` unchanged | PASS | live results keep `OK`; M5 dies; external order test; text rounding kept (N3 dies) |
| Q5 no new status; schemas drift-clean | PASS | `check_status_vocab` OK, `gen_schemas --check` OK, no `contracts/jsonschema` change in `2c0e4040..84c2c3db` |
| Q6 gates | PASS | table above |
| Q7 UAT | PASS with a test-case FAIL | UAT r1 below; screenshots read |

## UAT r1 (3fe4bc92)

Fresh UAT Runner subagent (sonnet, low), brief `tests/uat/run/2026-12-11-s14-7b-uat-r1/brief.md`, report `…/REPORT.md` (saved by the verifier from the runner's hand-back; the runner may not write report files).

- Part A (live case, GUI): 12 PASS, 1 FAIL (test case). A6 expected a "touched" mark in the Model tree; FreeCAD 26.3 shows none, only the Recompute toolbar button turns active. `verify_state` on `Pad`: satisfied. A13 `verify_state` on `Fillet`: satisfied.
- Part B (TC-07-04, -05, -06, -07, -08, -09, -17, -21): 8 PASS. No `stale.*` warning in any result. TC-07-09 pixel size comparison NOT RUN (script bbox 10 x 10 x 20 instead).
- Verifier read `a2-after-deferred-edit.png`: block at the old height, Recompute button active. `a3-after-recompute.png`: taller block, Recompute button grey. Both agree with the runner.
- Not re-run in the GUI at 84c2c3db. The 84c2c3db change is in `stale.py`, `documents.py` and the MCP text path; it is covered by full infc, both sweeps and the live bridge check above.

## Defects and findings

No product defect.

- **F1 (low, test).** `tests/infc/test_stale_warnings.py` `DependencyGraphTest.test_should_still_measure_when_the_dependency_graph_is_cyclic` is vacuous at 84c2c3db: its fake raises from `OutListRecursive`, which `stale._scope` no longer reads (it reads `OutList`). N2a and N2b pass all 31 infc tests; only the external fakes kill them. No real-FreeCAD cycle reaches the walk.
- **F2 (low, hygiene).** `tests/uat/run/2026-12-11-s14-7b-uat/mcpcall.py` (builder UAT helper) is not `ruff format` clean.
- **F3 (low, test case).** UAT brief A6: FreeCAD 26.3 marks a deferred edit by the active Recompute button, not by a tree mark.
- **F4 (note, pre-existing).** TC-07-08/-21: on a corrupt STL, `trimesh_stl.readable` fails with an unrelated cause (`No module named 'charset_normalizer'`; `'Scene' object has no attribute 'is_watertight'`). Verdict still SPEC_FAILED.
- **Observation (pre-existing, not 14.7b).** `query_mass_properties` of a PartDesign `Fillet` returns `com: null` before and after the recompute (`queries.py:614`, `com = metrics["com"] if (is_solid and metrics["com_readable"]) else None`, same at 2c0e4040).
- Builder's doc mismatches (design says "planned", query tools also warn, write-time warnings for `verify_export_*`) stand; not edited.

## End state

Container `fcb-desktop` running the 84c2c3db image, FreeCAD pid 560, `document_list` empty. No verifier process running. Scratch exports and mutants under the session scratchpad and `/tmp/fcb-verify-147b/` (container). No `freecad-buddy-workdir/` in the repo. No commit made. New files: this report, `tests/uat/run/2026-12-11-s14-7b-uat-r1/`.
