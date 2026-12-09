# Story 14.3 round 4: leader triage

Base: 5f08692f. Reports: `redteam-14-3.md`, `verify-14-3.md`, `review-ledger-14-3.md`.
Each non-doc fix needs a test that fails first, or a mutant that the new test kills.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R4-1 | red team RT-1 (medium, reproduced) | `src/freecad_buddy/adapters/rpc_client.py:143-149` (5f08692f): records from all `v*` folders are ranked by file time, so a malformed record (JSON list instead of object, or a pid >= 2**63) in any folder can be read first; `AttributeError` / `OverflowError` from `pid_alive` escapes `discover()` / `pin()` / `call()` and the GUI proxy exits (`hosts/gui_external/entry.py:146`). Regression: 557364f1 and 882125f2 return the live record for the same files. | Skip a record that is not a JSON object, and skip the file when `pid_alive` raises (match the listener's own sweep behaviour). Tests: both reproductions from `redteam-14-3.md` red on 5f08692f, green after. Regression risk: a valid live record must still win — keep the cross-folder newest-file test and the older-folder live-record test green. |
| R4-2 | red team RT-2 (low) | No test covers the per-file stat guard or the outer glob guard in `_live_records` (removing either keeps `test_rpc_client` 22/22 green). | Add one test per guard (file vanishes between glob and stat; folder unreadable) that fails when the guard is removed. |

## Not fixed, with the reason
- none

## After the fixes
Host gates (ruff, 5 scripts checks, `pytest tests/external`); then three NEW lens subagents on 5f08692f..<new head> (product code changed). Verifier-14-3 re-runs gates and kills a mutant on each new guard. This is round 4: the story already used three rounds; it runs with a fresh builder (handoff rule). If round 4 does not pass, the leader stops and asks the user.
