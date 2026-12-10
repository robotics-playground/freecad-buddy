# Story 14.2 round 4: leader triage (verifier lows)

Base: a62105e6. Report: `verify-14-2.md` (PASS). Test-only round.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R4-1 | verifier D1 (low, test gap that hides a stale-link mutant) | Mutant f8 (`_members` returns `[obj]`, so `ElementList` elements leave the key) survives: `tests/infc/test_fingerprint_link_cache.py:172` has no warm-up pass, so the element-move test never hits a warm cache | Add the warm-up pass (fingerprint twice before the element change) or compare the cached result with `fresh=True`; prove f8 now turns the test red, and the head stays green |
| R4-2 | verifier D3 (low, test-case defect) | TC-05-13 expects 3 visible edge lengths, but the golden box opens in TOP view | Fix the UAT case (set the view the case needs, or change the expectation to what the opened view shows), with the reason in the case |

## Not fixed, with the reason
- D2 (pre-existing, not 14.2): the plain-object `isEqual` cache keeps a shape's first serialization; a box's serialization changes once an array links it, so cached ≠ fresh digest on such documents (`document_undo` then matches by invariants, not byte-exact). Direction is safe (a false "changed", never a false "unchanged"); base 37f81816 gives the same numbers. Deferred-work entry by the leader; candidate for Story 14.10 (overhead/fingerprint harness) or a later fingerprint story.
- H1 (TC-02-14 tree toggle selects the document root): harness follow-up, not 14.2.

## After the fixes
Targeted infc in the container under a private path (no rebuild — test-only); host gates in an export. No lens round.
