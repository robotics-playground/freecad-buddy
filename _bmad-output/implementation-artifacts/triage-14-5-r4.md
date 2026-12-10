# Story 14.5 round 4: leader triage (test-only, verifier survivors)

Base: 4408d600. Report: `verify-14-5.md` (PASS on product). Test-only round; no product change.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R4-1 | verifier V-1 (medium, false pass) | Mutants R1 (remove the post-envelope cancel swallow in `src/freecad_buddy/adapters/call_progress.py`) and R1b (always re-raise) survive: the committed sweep in `tests/external/test_call_progress.py` uses only `script_exec` and counts audit lines; with the swallow gone, the not-sent branch writes an `after` with verdict null, so the count stays 2 | Parametrize the headless sweep with a non-exec mutation (`document_object_delete`, args `{"doc": "A", "objects": ["Box"]}` per the verifier) and assert, whenever the call was sent, that the `after` verdict equals the answer status (OK for a call that ran). Prove R1 and R1b now turn the sweep red (verifier's probe: turns 8–10), head green. |
| R4-2 | verifier V-2 (low) | Mutant M5c (post-acquire cancel check in `hosts/rpc_proxy.py` `CallQueue`) survives | Add a test where the cancel lands exactly at the queue turn (after acquire, before send): the call is never sent; M5c must die. |

## Not fixed, with the reason
- V-3 (M1b, no-token test observes no session): equivalent mutant; accepted.

## After the fixes
Host-only tests; prove each mutant red/green in an export; no image rebuild. Then merge 14.5 and PAUSE (decision 34).
