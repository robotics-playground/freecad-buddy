# Story 14.5 round 3: leader triage (red team high)

Base: 74637454. Report: `redteam-14-5.md` (no double apply or lost call; queued cancel never sent; ticks correct; relay mapping correct).

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R3-1 | red team RT-1 (high, Q4 audit/suspect completeness) | A headless client cancel that lands 1–3 event-loop turns after the FreeCAD call finished escapes from the task-group exit (`src/freecad_buddy/adapters/call_progress.py:140`) and skips the bookkeeping in `src/freecad_buddy/adapters/mcp_server.py:312-332`: a mutation that ran (`document_object_delete`) gets 0 audit lines; `script_exec` keeps only `before`. Real-SDK sweep turns 8–10: "sent 1 audit 0". Baseline 59be8721 has no such row. | Once the worker thread has returned an envelope, the bookkeeping (audit `after`, suspect mark/clear) must complete before any cancel surfaces: shield the group exit after the thread returns (or catch the cancel once the envelope is set), run the bookkeeping, then let `surface_cancel` raise. Regression test: the red team's sweep (cancel at loop turns 0–29) shows audit 2 whenever sent 1, on both fronts. |
| R3-2 | red team RT-2 (low) | A cancel before the worker thread starts (run_sync checkpoint, or a full thread limiter) leaves an orphan `before`; nothing is sent | Same fix path: a call never sent writes no `before`, or writes a closing `after` with a not-sent outcome — pick the one that matches the audit contract (`contracts/audit`), test it. |

## Not fixed, with the reason
- Pre-existing SDK behaviour (`RequestResponder.cancel` does not check `_completed`, so a cancel during `respond()` ends the session): not counted against this story (it narrowed the window: baseline GUI died at 5 sweep turns, now 1). Record as a known upstream limitation in the report; candidate upstream issue for the user.

## After the fixes
This is the story's third counted round. Host gates in an export; the red-team sweep as a committed test; no image rebuild unless FreeCAD-side files change; if the product patch exceeds ~60 lines, three new lenses. If the round does not pass, the leader stops and asks the user.
