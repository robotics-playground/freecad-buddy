# Scripted UAT run

3 scenarios: 0 PASS, 0 FAIL, 3 ESCALATE.

| Scenario | Title | Launch | Verdict | Capture |
|----------|-------|--------|---------|---------|
| TC-03-20 | A moved external-geometry source that rides its support commits with a clean audit | default | ESCALATE | /repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/runner-r0b/captures/TC-03-20.png |
| TC-04-18 | feature_pattern occurrences and conditional requirements | default | ESCALATE | /repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/runner-r0b/captures/TC-04-18.png |
| TC-05-08 | Undo unavailable is recorded, not misread as the #6031 defect | FREECAD_BUDDY_AUTO_APPROVE=0 | ESCALATE | /repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/runner-r0b/captures/TC-05-08.png |

## Escalation queue

### TC-03-20: ESCALATE

- agent check: The runner takes no before capture (the test case takes it in edit mode with the Isometric view, in the Given, and again presses Isometric after reopening edit mode, because closing edit mode restores the earlier camera), and the projected external curve is drawn only in Sketcher edit mode: judge the capture as one whole plate 30 mm thick (the committed length), no torn, missing or black face, with the BossProfile circle on its top face; then open BossProfile in edit mode (test case Preconditions), press the `Isometric` push button by its element token and the Fit All toolbar button, wait 8 s, and judge the circle at radius 4 and the external curve along a real plate edge, not hanging in space; no error dialog or red error marker. The script does not check these Thens; check each one in the gate run: Given: whole-document query_dependencies has edge BossProfile -> PlatePad (encoded as the object form) (comparison op); Given: intact state captured (tc-03-20-before.png) (GUI action).

### TC-04-18: ESCALATE

- agent check: The runner takes no before capture: capture the plate after the first fit, before the refused calls, and compare it with the runner's capture; the hole count must be one in both, any extra bore means a refused pattern partly ran.

### TC-05-08: ESCALATE

- agent check: The script does not check these Thens; check each one in the gate run: Given: pre-mutation window framed and captured (tc-05-08-before.png) (GUI action).

## Agent review

Sample seed 331533412 (drawn). The agent reads these captures (tests/uat/test-plan.md §9); the scripted pixel check grades the rest.

- TC-03-20 (escalate): /repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/runner-r0b/captures/TC-03-20.png
- TC-04-18 (escalate): /repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/runner-r0b/captures/TC-04-18.png
- TC-05-08 (escalate): /repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/runner-r0b/captures/TC-05-08.png
