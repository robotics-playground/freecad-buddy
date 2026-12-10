# UAT r2: TC-10-07 and TC-10-08 (H1 host, code dbb0cc97)

## TC-10-07: PASS with two notes
- script_exec (timeout_s 30): status TIMEOUT after 30.06 s. marshal_timeout true, maybe_still_running true.
- Message: "the headless worker did not answer script_exec within its 30 s budget; the body may still be running and the document is now suspect: do not blind-retry, run a query_* read first to confirm the document still responds".
- Worker CPU (pid 30989) grew 45 s to 50 s in 3 s: not preempted.
- Probe 1 (3.6 s after envelope, at 33.62 s): 0.12 s, TIMEOUT, quarantined true, no marshal_timeout, "not dispatched: the session is quarantined while a timed-out script_exec call still runs in the headless worker; ...".
- Probe 2 (65.16 s): WORKER_CRASHED, quarantined true, message has "has run past twice its 30 s budget" and "restart the headless host". Worker pid still alive.
- Probe 3 (85.18 s): OK.
- Audit log: one `script_exec` line with verify_verdict TIMEOUT.
- Visual: before.png, after.png, after2.png read. Window paints, no Not Responding, no modal, sphere drawn whole.
- Note 1: the camera differs between before.png (navigation cube TOP, view from above) and after.png (rotated, isometric-like). Cause not isolated. after.png and after2.png are identical and tc-10-08-after.png matches them, so it changed once, before or during the H1 timeout, and stayed stable.
- Note 2: `fcb_py.sh` mangled FREECAD_BUDDY_AUDIT_LOG under macOS bash 3.2.57 (stderr: `looks like a host path`). The audit file was written at the container path `/home/cua/\/repo\/tests/uat/run/2026-12-11-s14-4b-uat-r2/evidence/tc-10-07-audit.jsonl`. I copied it with docker exec cat into evidence/tc-10-07-audit.jsonl.

## TC-10-08: PASS with deviation
- script_exec on D: INVALID_INPUT, message "document-suspect: a prior call timed out on this document and its body may still be running; run a query_* read to confirm the document still responds before mutating".
- tc-10-08-D.marker absent. Stderr gained no new line. Audit has script_exec INVALID_INPUT.
- script_exec on E: OK, tc-10-08-E.marker existed (removed in cleanup).
- gui_external/entry.py: grep -c document-suspect = 0. rpc_listener.py:472 has the listener wording.
- Visual: tc-10-08-after.png read. Window alive, same scene as tc-10-07-after.png.
- Deviation: tc-10-08-before.png was NOT captured. The mutation calls ran first by my sequencing error. The 07 after2.png serves as the baseline.

## Final state
H1 host and client stopped (no headless process). GUI sphere document closed (document_list: 0). FreeCAD pid 585 running.
Files: client.py, client-log.jsonl, evidence/.
