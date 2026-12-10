# UAT run 2026-12-11-s14-4b-uat-r1 (TC-10 short regression)

Head dbb0cc97, FreeCAD 26.3.0 in container fcb-desktop (pid 585).

| Scenario | Verdict | Note |
| --- | --- | --- |
| TC-10-03 | PASS | B refused busy in 0.21 s, closed (recv b''); C got `auth failed`; document_list OK; addon.log refusal count 1, no crash lines; before/after PNG show same box, no dialog. |
| TC-10-05 | PASS | Preview returned status OK after 136.1 s (> 60 s, not TIMEOUT); document_list OK on same connection; stderr has no `timed out`/`connection reset`; no FCB_TMP_prev_* handle or folder; GUI unchanged (before/after PNG byte-identical). Workload had to be tuned: 130-sphere fuse chain gave TIMEOUT at 180 s (attempt1 files); 100 spheres gave 136 s. before.png is a copy of tc-10-03-after.png (no GUI action in between). |
| TC-10-07 | FAIL | script_exec on D (75 s body) returned status OK after 75.05 s, not TIMEOUT at 30-31 s. No quarantine, no suspect flag; q1/q2/q3 on E all OK (0.05 s, 0.01 s, 0.02 s). Cause: `DEFAULT_TIMEOUT_S = 120.0` in src/freecad_buddy/usecases/script_exec.py:66; the TC assumes a 30 s budget and passes no `timeout_s`. TC text is stale, or product default changed. Not re-run with `timeout_s: 30` (not allowed: no improvising). GUI visual unchanged. The audit log file `tc-10-07-audit.jsonl` was not created (no TIMEOUT line to check). |
| TC-10-08 | NOT RUN | Run stopped after TC-10-07 FAIL; its precondition (D suspect) is not met. |

Evidence (evidence/): tc-10-03-before/after.png, tc-10-03-clients.txt, tc-10-05-before/after.png, tc-10-05-client.out, tc-10-05-result.json, tc-10-05-server.stderr.log, tc-10-05-attempt1-n130-*, tc-10-07-before/after.png, tc-10-07-client.out, tc-10-07-result.json, tc-10-07-server.stderr.log.
Helper scripts in run folder: tc1003_clients.py, mkheavy.py, h1client.py, h1_0708.py, calib.py, heavy.FCStd.

Final state: H1 host and client stopped (no headless process); GUI document closed; FreeCAD still running.
