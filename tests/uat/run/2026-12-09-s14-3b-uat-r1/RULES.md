# Phase rules: UAT run 2026-12-09-s14-3b-uat-r1

Read this whole file before you start. Read `RUN-CONTEXT.md` next to it.

## Setup facts

- Repo (host): `/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy`. Container sees it read-only at `/repo`; only `/repo/tests/uat/run/` is writable.
- Run folder: host `$RUN_DIR` = `/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-uat-r1`; container `/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1`. Evidence goes to `$RUN_DIR/evidence/`.
- In every MCP tool argument and every cua-driver argument, `$PROJECT_ROOT` is `/repo` and `$RUN_DIR` is `/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1`.
- Env for host Bash: `export PROJECT_ROOT=/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy RUN_DIR=$PROJECT_ROOT/tests/uat/run/2026-12-09-s14-3b-uat-r1 FCB_USER_DIR=/home/cua/.local/share/FreeCAD/v26-3 FCB_CONFIG_DIR=/home/cua/.config/FreeCAD/v26-3 RUN_DIR_C=/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1`.
- FreeCAD 26.3 runs ONLY in the container `fcb-desktop`. Never start FreeCAD or freecadcmd on the host.
- Tools. Load them first with ToolSearch (`select:` the names you need, or keyword search):
  - `mcp ...` in a test case = MCP server `freecad-buddy-docker` (`mcp__freecad-buddy-docker__<tool>`).
  - `cua-driver` / `"$FCB_CUA" <tool>` in a test case = MCP server `cua-driver-docker` (`mcp__cua-driver-docker__<tool>`) with the same JSON (container paths).
  - Host harness limit (record, do not fix): `scripts/automation/fcb_cua.sh` and `fcb_py.sh` do not run on this macOS host (bash 3.2 has no `mapfile`; files are mode 644). Map them:
    - `echo '<json>' | "$FCB_CUA" <tool>` -> `mcp__cua-driver-docker__<tool>` with that JSON, or `echo '<json>' | docker exec -i -u cua fcb-desktop bash -c 'eval "$(fcb-session-env)"; /usr/local/bin/cua-driver call <tool>'`.
    - `"$FCB_PYTHON" <args>` -> `docker exec -u cua fcb-desktop fcb-py <args>` with `/repo` paths; pass env with `docker exec -e NAME=value`.
  - Never use the `cua-vm` server, host `cua-computer-use`, or host `freecad-buddy`.
- FreeCAD control: `docker exec -u cua fcb-desktop fcb-freecad start|stop|status`. Ready when `curl -fsS http://127.0.0.1:18765/healthz` shows a number in `freecad_pid`. Pid and window: `mcp__cua-driver-docker__list_windows` (title `FreeCAD 26.3.0...`).
- Menu route, pixel points, tree row toggle, GUI routes in the container: `tests/uat/test-plan.md` §6. Fit rule: §3 rule 5 (Fit All toolbar button by `element_token` when the MCP fit is under test or not `OK`; Show All Objects leaf before fitting a golden or fault model).
- Process commands in the container: `tests/uat/test-plan.md` §6 "Process commands".

## Never

- git commit, reset, checkout, stash, switch, restore, clean, rebase, push.
- Edit anything outside `$RUN_DIR`: no edit of `src/`, `tests/uat/runner/`, `tests/uat/scenarios/`, `tests/uat/testcases/`, `scripts/`, `benchmarks/`, `.knowledge-base/`. A wrong test case is a finding, not an edit.
- Open `benchmarks/*/heldout`. Open any file under `/Users/tannt/Work/GIT/Personal/Sources/3d-printer-ender2v2`.
- Delete or move files outside `$RUN_DIR` and container `/tmp`, except a step a test case itself writes (for example TC-01-01 rotates the container `addon.log`).
- Touch the `litellm` containers. Run `docker compose` build/up/down. Restart the container.
- Retry a check to get a PASS. A failed check is a finding.

## Always

- One scenario at a time, each from its own Given, in the order of the test case file.
- Run each Given verify command. A Given that cannot be met: the scenario is `BLOCKED (<reason>)`, unless the test case says what to do.
- Every scenario closes with a fit and a `cua-driver-docker` `get_window_state` capture with `screenshot_out_file` under `/repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/evidence/`. `Read` the PNG and describe what is on screen in one sentence (part present, whole, not clipped, right shape, any dialog). A visual Then not read = FAIL.
- `verify_state` status other than `satisfied` (`unknown`, `unsatisfied`) is a FAIL of that Then.
- A cua-driver call exits 0 on a tool error: judge by its text.
- Grade every Then as written. Not met literally = FAIL with one cause class: `product defect`, `test-case defect`, `harness limit`, `agent execution fault`.
- On a FAIL: save the diagnostic state first (capture, `document_list`, `query_tree_summary`, the relevant `addon.log` tail read with `docker exec -u cua fcb-desktop tail -n 80 $FCB_USER_DIR/freecad-buddy/addon.log`), then run the scenario Cleanup and go on, so the next scenario starts from its own Given. Write what state you saw.
- Run the watchdog between test case files: `docker exec -u cua fcb-desktop fcb-py /repo/scripts/automation/uat_watchdog.py --pid <pid> --window <window id> --since "<phase start, e.g. 2026-12-09T23:40:00+07:00>"`. Exit 1 = stop and report.
- Decisions cite the deciding line in `docs/intent.md`, `_bmad-output/specs/spec-freecad-buddy/SPEC.md` or `ARCHITECTURE-SPINE.md` when a Then contradicts design.
- At phase end: FreeCAD started with `fcb-freecad start`, healthz shows a pid, `document_list` shows 0 open documents, no dialog open. Nothing else of yours running.

## Output

Write `$RUN_DIR/phase-<id>.md` with:

```
# Phase <id> — <session id / your agent name>
Start, end (ISO +07:00). FreeCAD pid(s) used.
| Scenario | Priority | Verdict | Evidence | Note (failed Then, actual vs expected, file:line) |
FINDINGS: one line each, cause class, scenario id.
LAUNCHES: one line per fcb-freecad start (time, pid, env).
```

Verdicts: `PASS`, `FAIL (<cause class>)`, `NOT RUN (<what is missing>)`, `BLOCKED (<why not applicable>)`.
Reply to the lead with at most 15 lines: phase id, counts per verdict, the FAIL / NOT RUN ids with one line each, the path of the phase file.
