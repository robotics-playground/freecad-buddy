# Story 14.4b: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-4b.md`. Source: `build-14-4b.md`, spec triage.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | Q2/Q3/Q5 | medium | blind, edge, gap r1 | fixed (72bb57ad, f8e7f985, 2d5851f7; 82/-6 product lines total) | second script_exec mapped to bridge.busy; pump keeps its queue after a raising call; a listener busy does not count toward the hung hint (it proves FreeCAD is alive); real Qt pump class tested |
| RT-1 | Q2/Q5 | medium | redteam-14-4b | fixed-proven (verifier: 3 mutants red; live hint at 11.3 s for a 5 s budget) | an abandoned call that never ends makes the GUI bridge answer bridge.busy forever with no hung/restart hint (proxy resets the count on earlier_call_running; marshal has no age limit); headless escalates after 2x budget |
| RT-2 | Q3 | low | redteam-14-4b | accepted | BaseException in pump.py:57-60 strands `_deferred`; unreachable in shipped code (Marshal._run catches BaseException) |
| R1-doc | — | doc | builder | epic close | data-contracts-design.md:81, :477 and integration-mcp-freecad.md:89, :441 say bridge.busy comes only from the proxy queue; marshal/pump sections lack the busy refusal and the pump queue |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | b1e3d798 → 2d5851f7 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-4b | 0 → 0 open (patched) | patched set | mediums | 0 |
| red team | dbb0cc97 | redteam-14-4b (opus/high) PASS | 0 → 1 product medium (RT-1) | — | 1 medium + 1 low | 0 |
| verify | dbb0cc97 | verifier-14-4b PASS | 0 → 0 | 6/6 mutants (marshal mutant fails the bounded H1 infc test, 27 s); repro x2 on the reference copy, no freeze | D1 test-case defect (TC-10-07 expects 30 s budget) | 0 |
| r2 | 4ab89c3e | builder-14-4b, no lenses (small) | 1 → 0 (verifier pending) | RT-1: 6 tests red on dbb0cc97, green after; test_call_queue.py:280 split within-2x / past-2x | 0 | 0 |
| verify r2 | 4ab89c3e | verifier-14-4b PASS | 0 → 0 | RT-1; repro run 3 no freeze; TC-10-07/08/10 PASS after case fix | 0 | 0 |

H1 evidence: `tests/infc/test_bridge_reentry.py` RED on 6faad525 (loop thread stuck after 20 s, FAIL 26.8 s), GREEN after (second call bridge.busy started:false, next call OK, 0.9 s). UAT on the reference copy: edit TIMEOUT 125 s, document_list at once = bridge.busy, OK at 209 s, no freeze.
