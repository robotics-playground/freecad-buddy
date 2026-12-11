# Story 14.1 round 3: leader triage (low batch)

Base: 22030256. Reports: `redteam-14-1.md`, `verify-14-1.md`. Verifier PASS; red team PASS. All rows low; fixed because each is small (fix before defer).

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R3-1 | red team RT-1 | `src/freecad_buddy/usecases/shim.py` `_set_scoped`: a stored `CompressionLevel` above INT_MAX makes the restore raise `OverflowError`; the key stays at 1 and the restore error hides the `saveCopy` error | Restore every key best-effort (one failing key does not stop the others) and never let a restore error replace an in-flight `saveCopy` error; if only the restore fails, raise it. Test with the type-faithful fake (red on 22030256). |
| R3-2 | red team RT-2 | `levels/level-*.json` record commit 3e2142b0 though the measured code was uncommitted; the comment says "6 and up are slower" on a level-6-only measurement | Make the comment state exactly what was measured (levels 0/1/3/6, which values); mark the JSON files' commit field as `3e2142b0+worktree` (or add a note file) — no re-measurement needed. |
| R3-3 | red team (not reproduced) | No mutation-path infc test checks `SaveThumbnail` is false inside the snapshot `saveCopy` and restored after | Add the infc test (spy inside the call). |
| R3-4 | verifier low | literal `None` in rollback text at `src/freecad_buddy/usecases/transaction.py:541` / `:545` (pre-existing) | Render the missing value as the existing message style expects (omit the clause or say "unknown"); test the text. Own commit. |

## Not fixed, with the reason
- Preview cleanup removes profile keys unconditionally (`tests/infc/test_preview.py:924-926`): test-only robustness; accepted.
- `document_save` zip level unchecked in tests: the verifier checked it independently (host zip read, Q4); accepted.
- Bench stock profile unrecorded: accepted (numbers already compared in the same session by the verifier).

## After the fixes
Host gates; targeted infc (`test_mutation_protocol`, `test_preview`) in the container under a private path; no image rebuild needed unless src outside shim/transaction changes; no lens round (low batch, < 60 lines). The leader re-runs the external tests itself and merges.
