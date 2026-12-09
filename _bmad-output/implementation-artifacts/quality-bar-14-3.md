# Story 14.3: quality bar

Base: 557364f1. Plan: `_bmad-output/implementation-artifacts/spec-14-3-move-to-freecad-26-3.md` (as amended by the leader approval below). Split per decision 11: 14.3 = image, baselines, timing, paths, UAT smoke, e2e; 14.3b = infc port to green, reference re-capture, CI/canary/package.xml pins, full UAT, feature-branch push.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | The 1.1.4 container infc baseline (ran / failures / errors / skipped, failing test names) is recorded BEFORE the image changes | decision 10 | `build-14-3.md` baseline section with pasted runner tail and the image digest it ran on |
| Q2 | The `fcb-desktop` image runs FreeCAD 26.3 from `FreeCAD_26.3-Linux-x86_64.AppImage` pinned by SHA-256; a wrong digest fails the build | AD-11; project-structure §5.2 | Dockerfile checksum step; verifier break-once (wrong digest -> build fails) |
| Q3 | On the rebuilt container `query_capabilities` reports `freecad_version` starting `26.3` | AD-11; CAP-4 | E2E call via `freecad-buddy-docker`, output pasted |
| Q4 | `cua-driver-docker` reads the FreeCAD 26.3 widget tree (AT-SPI) and captures a screenshot; `check_harness.py` passes | CLAUDE.md §9; close-loop proof 2026-12-09 | `uv run python tests/close-loop/check_harness.py` counts; screenshot path + leader-decoded image |
| Q5 | Every `v1-1` user-data path the code or scripts use resolves to `v26-3` on 26.3; no 1.1 compatibility path is added | AD-11 ("26.3 only"); stories.yaml 3 | `uv run pytest tests/external -q` (named path tests); grep shows no remaining `v1-1` outside history docs |
| Q6 | Unrelated VarSet change on a COPY of the reference document recomputes at least 5x faster on the 26.3 image than on the 1.1.4 image (research 32 s -> 4.3 s); absolute values reported beside | CAP-4; decision 5 | timing script output, both images, n>=3 each, in `build-14-3.md` |
| Q7 | The 26.3 container infc baseline is recorded (same fields as Q1) | decision 10 | `build-14-3.md` |
| Q8 | Headless e2e sweeps run against the 26.3 container; any new failure versus the 1.1.4 run has a cause class | CLAUDE.md §9 | `run_mcp_e2e.py`, `run_mcp_edge_cases.py` counts |
| Q9 | Host gates: ruff clean; scripts checks pass; `pytest tests/external` adds no failure beyond the 18 host-environment ones (plan Appendix A) | ci.yml; plan §3 | gate commands with counts |
| Q10 | CLAUDE.md is not edited; the lines naming 1.1.4 / Python 3.11 are listed for the user; spine/design mismatches (for example spine "py3.11" vs AppImage Python 3.13) are reported, not edited | Story boundaries; decision 5 | report section |
| Q11 | The original reference FCStd is never opened or written; FreeCAD never runs on the host | user rule; Environment block | report statement + verifier check of shell history / process list |

Levels marked RUN: Unit (host pytest/ruff/scripts), Integration (container infc baselines), E2E (sweeps, timing, `query_capabilities`), UAT (smoke: close-loop journey on 26.3 with screenshot). Full UAT suite and GitHub CI run: 14.3b.
