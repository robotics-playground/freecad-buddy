# Phase R0b - scripted runner rerun (tc-03-20, tc-04-18, tc-05-08)
Start 2026-12-09T23:54:31+0700, end 2026-12-09T23:55:18+0700. Exit code 0. Seed 331533412 (drawn). Console: runner-r0b-console.log. FreeCAD pids in run: 32488, 32684. After run: restarted, pid 32977, no document opened.

| Scenario | Verdict | Review reason |
|---|---|---|
| TC-03-20 | ESCALATE | agent check: judge whole plate 30 mm thick, BossProfile circle on top face; open BossProfile in edit mode, Isometric + Fit All, circle radius 4 and external curve on a plate edge. Not scripted: Given query_dependencies edge BossProfile -> PlatePad; Given before capture. |
| TC-04-18 | ESCALATE | agent check: capture plate after first fit before refused calls, compare with runner capture; hole count one in both. |
| TC-05-08 | ESCALATE | agent check: Given pre-mutation window framed and captured not scripted. |

Findings (results.json findings/disagreements/errors): none, all empty for all three scenarios. Run errors: 0.
Pixel check: TC-03-20 extent 0.944 not touching edge; TC-04-18 same; TC-05-08 same. Capture paths in runner-r0b/captures/. Captures not judged.
Note: TC-05-08 Pad sample pixel rgb [0,0,0] (recorded, not judged).
Steps with non-OK status (expected refusals in scenario): TC-04-18 huge INVALID_INPUT; TC-05-08 undo_refused INVALID_INPUT, fillet RECOMPUTE_ERROR, repeat RECOMPUTE_ERROR.
