# UAT run 2026-12-11-s14-9-uat-r1: brief for the UAT runner

Story 14.9 (`feature_freeze` / `feature_unfreeze`, D-4 GUI restore). Code under test: commit
f370a670, installed in the `fcb-desktop` image (verifier checked: 96 addon files equal f370a670).

## Run

- Run folder (host): `tests/uat/run/2026-12-11-s14-9-uat-r1/` = container `/repo/tests/uat/run/2026-12-11-s14-9-uat-r1/`.
- Evidence: `evidence/` there. Results: `RESULTS.md` there.
- Cases (read at the commit: `git show f370a670:tests/uat/testcases/TC-19-freeze-and-unfreeze.md`):
  TC-19-01, 02, 03, 04, 05, 07, then TC-16-04
  (`git show f370a670:tests/uat/testcases/TC-16-lean-agent-loop.md`, section `### TC-16-04`).
- TC-19-06 (CAP-7) is NOT in this run: the verifier times it separately. Write it as `NOT RUN (verifier CAP-7)`.
- Private drawer copy: container `/repo/tests/uat/run/2026-12-11-s14-9-uat-r1/evidence/drawer-copy.FCStd`.
  Never open anything under `3d-printer-ender2v2`. Never save the drawer copy. TC-19-02 saves only to
  `/repo/tests/uat/run/2026-12-11-s14-9-uat-r1/evidence/tc19-frz.FCStd`.

## Tools

- Bridge: MCP `freecad-buddy-docker` tools (`mcp__freecad-buddy-docker__*`), including
  `feature_freeze`, `feature_unfreeze`, `script_exec`. Paths in arguments are container paths.
- GUI: MCP `cua-driver-docker` (`mcp__cua-driver-docker__*`). Find FreeCAD with `list_windows`
  (or `list_apps`), then `get_window_state {pid, window_id, screenshot_out_file: "/repo/tests/uat/run/2026-12-11-s14-9-uat-r1/evidence/<name>.png"}`.
  Read each PNG with the `Read` tool on the host path and describe what you see.
- `verify_state`: only `satisfied` is a pass. `unknown` or `unsatisfied` is a FAIL for that check.
  A tree item label can match several rows (`multi_match`); then check a unique item (for example the
  Selection View entry) and say so.
- Forbidden: host FreeCAD, `cua-vm`, host `cua-computer-use`, host `freecad-buddy`, py-spy.
  Do not restart the container or FreeCAD. Do not edit any file outside the run folder. Do not commit.

## Grading

Per case: PASS / FAIL / NOT RUN, with each Then line and the actual value. Quote envelope fields.
A visual check needs a PNG you read. End state: close every document you opened
(`document_list` empty), no menu or dialog open.
