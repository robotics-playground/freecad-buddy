# Epic 14 status

Goal: GUI responsiveness and MCP call latency, per `_bmad-output/specs/spec-gui-responsiveness/SPEC.md` (CAP-1..CAP-8), 10 stories from its `stories.yaml`.
Done: 14.3 (story head ffe3b8a6), 14.3b (story head 11bbb8c8) — both merged into feat/gui-responsiveness
In progress: 14.1 — verifier PASS, red team PASS at 22030256; builder-14-1-r3 fixing a low batch (triage-14-1-r3.md); then merge.
Pre-existing failures (do not chase): host `pytest tests/external` 18 failed / 2108 passed / 4 skipped, all host-environment (plan Appendix A). Host 26.3 infc numbers in plan Appendix B were taken before the no-host rule; treat as 14.3 hints only.
Remaining: 14.1 snapshot, 14.2 link cache, 14.4 queue and budgets, 14.5 progress, 14.6 readOnlyHint, 14.7 recompute:false and auto-close, 14.8 document_batch, 14.9 freeze, 14.10 overhead budget
Branch / head: feat/gui-responsiveness @ 464549a8 (pushed, CI green); story branch feat/gui-responsiveness-14-1 from 3e2142b0
Blockers: none
Open decisions: none (decisions 1-10 in epic-14-decisions.md)
Open for the user to confirm: decision 9; every leader decision after decision 19; ACTION FOR THE USER: decide on reverting ~23 formatter-only files left unstaged by builder-14-1 (decision 26, list in build-14-1.md)
Agents alive: builder-14-1-r3 (low batch), verifier-14-1 (standby)
Next: commit records on feat/gui-responsiveness, approve 14.3 plan, builder branches feat/gui-responsiveness-14-3
Updated: 2026-12-09 at e8aac7ea

## Environment
Skill version: bmad-leader 9c214a97 (2026-11-17), SKILL.md sha1 4c1213333bd6
Host: macOS 25.6 arm64, zsh, user timezone +07 (Asia/Ho_Chi_Minh). Stays awake while the user session runs; no sleep guard set.
Shell and tools: BSD userland. Use `gtimeout` (Homebrew) for timeouts, not `timeout` semantics from GNU docs. `uv` at /opt/homebrew/bin/uv. Docker Desktop.
Container: `fcb-desktop` is amd64 under Rosetta. Set `DOCKER_DEFAULT_PLATFORM=linux/amd64` for compose builds. Rosetta hides `/proc/<pid>/exe` of other processes; read argv[0] from `/proc/<pid>/cmdline` instead.
Container repo mount: `../../..:/repo:ro` (the main working tree, read-only) plus `tests/uat/run` writable. A git worktree is NOT visible to the container, so builders work in the main tree on the Story branch.
FreeCAD: runs ONLY inside `fcb-desktop` (user rule 2026-12-09: never run FreeCAD on the host — no host FreeCAD.app, no host freecadcmd, not even for infc tests or benches). Container = 1.1.4 until Story 14.3 moves it to 26.3. Infc tests, timing benches and UAT all run via `docker exec -u cua fcb-desktop ...`.
GUI control and screen capture: MCP `cua-driver-docker` (runs `docker exec -i -u cua fcb-desktop fcb-cua-mcp`); it reads the element tree and captures screenshots. Bridge calls: MCP `freecad-buddy-docker` (http://127.0.0.1:18765/mcp). Do NOT use `cua-vm` (tart VM `factory-lab` of another project, port 8011) or host `cua-computer-use` / `freecad-buddy`.
Reference document: `/Users/tannt/Work/GIT/Personal/Sources/3d-printer-ender2v2/versions/v4/cad/sherpa-pico-sensor/sherpa-pico-sensor.FCStd` — READ-ONLY. Copy it to a private path before any run; never open or save the original.
Credentials: none needed. No push; remote `origin` is not touched.
In use: container ports 18765 (MCP proxy relay), noVNC per compose; host 8765 belongs to a host FreeCAD if the user opens one. `litellm` containers are the user's, never touch them.
Missing tools: none found.
Shared resources: working tree — builder of the current Story; `fcb-desktop` container + `tests/uat/run/<run>` — verifier / UAT runner of the current Story, one at a time; `dist/addon` — whoever runs `build_addon.py`, only the current Story's agent.
Known tree noise (decision 26): ~23 unstaged formatter-only files in the main tree (list in build-14-1.md); never stage/revert/format them; they make `tests/external` g2 leg-b fail in the main tree only — run external tests in a `git archive` export for the real result. Host pytest leaves `freecad-buddy-workdir/` in the repo root; delete it before committing.
Do not touch: `docs/references/FreeCAD` (leader's local clone, uncommitted), `tests/close-loop/check_harness.py` (user's uncommitted Rosetta fix), `CLAUDE.md`.
UAT harness proven 2026-12-09 (`tests/uat/run/2026-12-09-epic14-closeloop/REPORT.md`): `check_harness.py` 6/0; journey create doc + box, tree read and screenshot via `cua-driver-docker` `get_window_state ... screenshot_out_file=/repo/tests/uat/run/<run>/...png`; red after `document_close`, green after restore. Leader decoded `02-red-after-close.png` (empty tree, Start page). Rule: `verify_state` returns `unknown` (never `unsatisfied`) for a missing element, so any status other than `satisfied` is a FAIL. A fresh profile shows the "Welcome to FreeCAD" first-run panel on the Start tab.
Records: `_bmad-output/implementation-artifacts/epic-14-*.md`, per-story `quality-bar-14-<n>.md`, `findings-14-<n>.md`.
