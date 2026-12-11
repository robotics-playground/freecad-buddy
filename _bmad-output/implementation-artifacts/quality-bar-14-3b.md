# Story 14.3b: quality bar

Base: 3f57b741. Plan: builder-14-3b plan message (2026-12-09), spec `spec-14-3b-*.md` once written. Decision 11.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | In-FreeCAD suite in `fcb-desktop` on 26.3: 1533 (or more) run, 0 failures, 0 errors, on an image rebuilt from the story head | decision 11; ci.yml headless leg runs `tests/run_tests.py` | container infc log under `tests/uat/run/2026-12-09-s14-3b-infc/`; verifier re-run |
| Q2 | No assertion is loosened to hide a 26.3 change: every changed test expectation cites the 26.3 behaviour (`docs/references/FreeCAD` file:line or a container measurement) | spec 14.3 "never hidden by a loosened assertion" | per-test table in `build-14-3b.md`; reviewers |
| Q3 | Forced-snapshot rollback tests still reach the snapshot restore path on 26.3 (`via_snapshot` / `rolled_back_verified` through the snapshot), so story 14.1 keeps its proof path; each new plant has a red/green mutant check | AD-5; plan B7 | named infc tests; mutant evidence |
| Q4 | `query_screenshot` / render works headless on 26.3 (offscreen) with no visible window and no state leak across the suite; render cost reported | AD-2/AD-12 render rig; `design/integration-mcp-freecad.md` render section | infc render tests; e2e `query_screenshot`; timing line in report |
| Q5 | Headless e2e: `run_mcp_e2e.py` 29/29 and `run_mcp_edge_cases.py` all pass on 26.3 | CLAUDE.md §9 | sweep counts |
| Q6 | Pins: ci.yml both legs `freecad: "26.3"`; canary = latest `weekly-*` GitHub AppImage (`--appimage-extract`, same suites); `addon/package.xml` freecadmin 26.3; a pin test parses YAML and XML and goes red on a wrong pin | AD-11; project-structure §5.1/§5.2 | `tests/external` pin test + break-once |
| Q7 | Every committed FreeCAD-version reference is re-captured; old -> new listed. A measured geometry value (volume, area, counts, DoF, digest-derived numbers) that changes between 1.1.x and 26.3 is a FINDING with a cause, never a silent re-capture from the run under test | AD-11 Deferred row; quality rule | `build-14-3b.md` old/new table with cause column |
| Q8 | Deferred row 13 closed: no hard-coded `v26-3` in `fcb_py.sh`, `run_mcp_e2e.py`, `uat_watchdog.default_workdir` (+test), `tests/uat/runner/README.md`; V-1 Windows/macOS paths in the 4 `.knowledge-base` testing docs updated from FreeCAD source or marked unverified | deferred-work row 13; verify-14-3 V-1 | grep; tests |
| Q9 | Host gates: ruff clean; 5 scripts checks pass; `pytest tests/external` adds no failure beyond the known host-environment ones (`plan-epic-14.md` Appendix A) | ci.yml | counts |
| Q10 | Full UAT suite on 26.3 in the container, graded with cause classes; no step `unknown`/`unsatisfied` without a graded cause | CLAUDE.md §9; uat-run-practices | verifier + fresh UAT Runner (not the builder) |
| Q11 | GitHub CI on the feature branch is green after the leader's push | decision 3 | leader push + verifier CI watch |
| Q12 | FreeCAD never runs on the host; the original reference FCStd is never opened | user rule | verifier check |

Levels marked RUN: Unit (host), Integration (container infc), E2E (sweeps), UAT (full suite by verifier/UAT Runner), CI (after push).
