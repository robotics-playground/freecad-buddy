# Story 14.7a round 3: leader triage (red team + verifier gaps) — LAST allowed round

Base: ff23133d. Reports: `redteam-14-7a.md` (FAIL), `verify-14-7a.md` (PASS with test gaps). If this round does not pass, the leader stops and asks the user.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R3-1 | red team RT-1 (high, Q3/Q4) | The close passes and empties the set when its recompute rebuilt nothing (document `SkipRecompute`, `RecomputesFrozen`, or a user abort): `src/freecad_buddy/usecases/unverified.py:80-91` accepts a member that is still Touched, while `verify_recompute` fails the same document | The close passes only when, after its recompute, every non-frozen member is valid AND no longer Touched; a member still Touched (or a recompute that did not run) makes the close FAIL (`unverified.close_failed`, `started: false`, member stays in the set). Test with the red team's cases (SkipRecompute set; a recompute that rebuilds nothing). |
| R3-2 | red team RT-2 (high, Q2) | A deferred fillet/chamfer is not Touched after its op (the op recomputes inside, `features.py:1736`); after save, close and reopen, the seed (objects saved as Touched) drops it unchecked | Every object that joins the unverified set must be Touched in the document when the deferred edit commits (call `touch()` on members whose op recomputed them), so the saved file carries it and the reopen seed restores it. Test: deferred fillet, save, close, reopen -> member is in the set; next recomputing edit closes it. |
| R3-3 | red team RT-3 (medium -> leader: high, AD-5 proof soundness) | A failed deferred property-only edit always reports `rolled_back_verified`, even when the abort restored nothing (`transaction.py:428`): digest equality is vacuous for an edit that changes no shape | The deferred rollback proof also reads back the properties the op wrote (same read-back the normal proof uses) and compares them with the pre-op values; a mismatch reports the rollback as not proven (never `rolled_back_verified`). Test: the red team's real `run_mutation` repro goes red on ff23133d, green after. |
| R3-4 | red team RT-4 (medium) | `preview_dry_run` is `readOnlyHint: true` but now commits a close and rebuilds geometry on the LIVE document (the round-2 fix) | Keep preview read-only: run the close on the preview COPY only and bind the token to the copy's post-close digest; confirm runs the close on the live document first, then compares with the token. Test: preview with a non-empty set leaves the live document's undo list and set unchanged; preview->confirm still applies; a change between preview and confirm still refuses. |
| R3-5 | verifier G1 (medium, test gap) | No test pins that the close runs BEFORE the gate fingerprint (mutant M1b survives) | Add the test (verifier's scratch probe in `tests/uat/run/2026-12-10-s14-7a-uat-r1/` or its report); M1b must die. |
| R3-6 | verifier G2, G3 (low) | No test catches "close aborts instead of committing on fail" (M2) or "`document_undo` does not re-seed" (M6) | Add both tests; M2 and M6 must die. |
| R3-7 | red team RT-5 (low) | More frozen-unaware dirty-state copies: `usecases/preview.py:198`, `usecases/features.py:4432` (and `usecases/screenshot.py:161` from the builder) | Use the one `shim.is_frozen` detector at each site; one test. |

## Not fixed, with the reason
- RT-6 (refusal names every member): low; keep, but cap the listed names at 20 with a count if that is a one-line change.
- NR-1..NR-3 (cross-document XLink, TNP baseline): add the infc tests the red team names only if each is a small test; otherwise list them for 14.7b.
- Verifier O1 (restored object Touched outside the set, rebuilt by the next bracket): low; fixed indirectly if R3-2's touch rule also adds such an object to the set — state the behaviour.

## After the fixes
Every fix red on ff23133d and green after. Host gates in an export; full infc in the container (rebuild the image); both sweeps. Product patch will exceed ~60 lines: run three NEW lens subagents on ff23133d..<new head>. Then the verifier re-runs.
