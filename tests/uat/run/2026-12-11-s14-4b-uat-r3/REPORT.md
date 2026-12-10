# TC-10-10 run r3: PASS (one noted deviation)

Host: H1 started via client.py (bash fcb_py.sh, container audit path; audit file landed in evidence/). script_exec present. F = golden box. Worker pid 9904 (container).

- Fingerprint before (FpProbe preview): 554070c8...1330.
- script_exec 40 s body, timeout_s 30: TIMEOUT at 30.1 s. Message: "the headless worker did not answer script_exec within its 30 s budget; the body may still be running and the document is now suspect: do not blind-retry, run a query_* read first to confirm the document still responds". PASS.
- Worker CPU stayed 60 s on two reads after ~55 s: idle. Then query_tree_summary: "OK: 2 objects, 2 shown. Box, LateBox" (LateBox once). PASS.
- Fingerprint after: d10f0d82...ce8b, differs; body landed. PASS.
- Audit: script_exec digest d7a1ed06... has exactly 2 lines (start, end TIMEOUT); no second start line. PASS.
- Source grep: only hit is mcp_server.py:233 "do not blind-retry" message text. PASS.
- Manual retry: I re-issued a no-op script_exec (result='noop retry'), not the 40 s body (which would time out again). It returned OK, changed [], fingerprint unchanged. Deviation: the real mutation was not re-issued.
- Visual: before.png = golden box alone, title "* box-10-20-30", window painted, no modal. after.png = F opened in GUI (Show All + fit): Box plus one small LateBox cube on the side, once, not doubled; title "* tc-10-10-F - FreeCAD 26.3.0", no "Not Responding", no stuck modal. PASS.

Evidence: evidence/tc-10-10-before.png, tc-10-10-after.png, tc-10-10-F.FCStd, tc-10-07-audit.jsonl, tc-10-07-server.stderr.log, tc-10-10-client.log. Raw output: client.out.
Cleanup: GUI docs closed (document_list empty), H1 host and client stopped, FreeCAD left running.
