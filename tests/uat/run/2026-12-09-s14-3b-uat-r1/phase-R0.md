# Phase R0 - scripted runner
Start 2026-12-09T23:45:35+07:00, end 2026-12-09T23:51:13+07:00. Exit code 1.
Seed 2276065224, source drawn.
Counts: PASS 5, FAIL 3, ESCALATE 64, not_run 0 (72 scenarios, run errors 0).
FreeCAD restarted after run: pid 28131, healthz ok, no document opened.

PASS (review reason): TC-04-01 (first of TC-04), TC-04-02 (sample), TC-04-12 (no pixel check), TC-14-02 (first of TC-14), TC-14-07 (None)

| Scenario | runner verdict | review reason | failed checks (step, expected, actual) |
|---|---|---|---|
| TC-03-20 | FAIL | fail | move.status expected SPEC_FAILED, actual OK; mutation.rolled_back expected true, actual false; tnp_audit.status expected FLAGGED, actual CLEAN; findings.0 verdict/owner/prop expected REPOINTED/BossProfile/AttachmentSupport, actual absent; post_verify.explanation expected "TNP audit flagged ...", actual null; mass volume.value expected 12000.0+/-12.0, actual 72000.0 |
| TC-04-18 | FAIL | fail | tree_given.text and tree.text expected regex of the plate tree (framing line + BODY PlateBody ... tree), did not match |
| TC-05-08 | FAIL | fail | undo_off.structured_content.value_repr expected "0", actual "1" |
| 64 other scenarios | ESCALATE | escalate | none failed; agent_check Thens left for phase agents (see runner/summary.md Escalation queue) |
