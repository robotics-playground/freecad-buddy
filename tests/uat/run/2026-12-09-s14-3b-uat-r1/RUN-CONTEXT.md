# Run context: 2026-12-09-s14-3b-uat-r1

Full UAT suite on FreeCAD 26.3 in `fcb-desktop`, Story 14.3b gate Q10.

| Item | Value |
|------|-------|
| Branch | `feat/gui-responsiveness-14-3b` |
| Code SHA | `4495be7b` (HEAD `f7d27529` adds docs only) |
| Working tree vs HEAD under `src/ addon/ scripts/ tests/ benchmarks/ .github/` | `tests/close-loop/check_harness.py` (user's Rosetta fix, not UAT input); `tests/uat/APPENDIX-B-environment-setup.md` (verifier fix, `evidence/baseline-tracked.diff`, SHA-256 in lead notes) |
| Image | `fcb-desktop:local`, built 2026-12-09 22:33 +07; installed `Mod/FreeCADBuddy/freecad_buddy` equals `git archive 4495be7b src/freecad_buddy` (diff -rq, no output) |
| FreeCAD | 26.3.0 (`H1 ok 26.3.0`), `/opt/freecad/AppRun` in the container |
| Host FreeCAD | none (rule). Host profile `user.cfg` is not touched by a container run |
| MCP | `freecad-buddy-docker` (`http://127.0.0.1:18765/mcp`) |
| GUI | `cua-driver-docker` (cua-driver 0.28.1 in the container) |
| Lead | verifier-14-3b |

## Scope and phases

| Phase | Scenarios |
|-------|-----------|
| R0 | scripted runner: every file of `tests/uat/scenarios/` (72), drawn seed |
| P1 | TC-01 (15) |
| P2 | TC-02 (18) |
| P3 | TC-03 (21) |
| P4 | TC-04 (24) |
| P5 | TC-05 (18) |
| P6 | TC-06 (12), TC-17 (1), TC-18 (4), TC-99 (5) |
| P7 | TC-07 (21) |
| P8 | TC-08 (21) |
| P9 | TC-09 (23) |
| P10 | TC-10 (14), TC-20 (2), TC-21 (4) |
| P11 | TC-11 (19) |
| P12 | TC-12 (15), TC-16 (7) |
| P13 | TC-13 (18) |
| P14 | TC-14 (16), TC-15 (7) |

In a phase, a scenario with no file in `scenarios/` is run in full by the phase agent. A scenario
with a runner file is graded on R0 for its scripted Thens; the phase agent re-runs it from its Given
only to check its `agent_check` Thens and its visual Then (the precedent of run 2026-11-18-01, R0a).

Selection rule: whole suite (285 scenarios). Gate 1 = TC-01..TC-14; TC-15..TC-21 reported beside
it; Gate 2 = TC-99.

Evidence naming: `evidence/tc-xx-yy-<what>.<ext>`; runner output in `runner/`; one phase report
per phase `phase-<id>.md`.

## Concurrent change

From about 00:05 +07 the builder runs a fix round (`triage-14-3b-r3.md`) in the same working tree,
which the container sees live at `/repo`. The product under UAT is the installed addon of the image
(no rebuild), so it stays `4495be7b`. Repo scripts the run calls (`scripts/automation/uat_watchdog.py`,
`tests/uat/runner/`) may change under the run; any such change is recorded per phase.
