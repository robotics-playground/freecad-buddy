# Story 14.3b: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-3b.md`. Triage source: `build-14-3b.md` § Review (round 1).

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-E1 | Q6/Q11 | high | edge r1 | fixed-unproven (CI) | canary in-FreeCAD suite now under `xvfb-run` + software GL; proof only after push |
| R1-E2/E3 | Q1 | medium | edge r1 | fixed-unproven (round 2) | script transaction booked on every other open document, skipping one with a pending transaction; new test |
| R1-E5 | Q4 | medium | edge r1 | fixed-unproven (round 2) | face whose tessellate raises is skipped |
| R1-E6 | Q4 | medium (leader raised from low) | edge r1 | open | offscreen scene draws no App::Link: headless screenshots of link-built documents render empty (regression from 1.1.4 `subgraphFromObject`) |
| R1-B8 | Q7 | medium | blind r1 | fixed-unproven (round 2) | `:H<hex>` naming hash differs between runs of one build; `comparable_frame` ignores it; unit test |
| R1-B11 | Q2 | medium | blind r1 | fixed-unproven (round 2) | layer-zero test on real 26.3 invalid-fillet state |
| R1-B14 | Q3 | medium | blind r1 | fixed-unproven (round 2) | `abort_restores_nothing` restores its binding in `finally` |
| R1-E11/B3 | Q1 | medium | edge, blind r1 | fixed-unproven (round 2) | `purgeTouched` only when every geometry bbox signature is unchanged |
| R1-E7 | Q4 | low | edge r1 | accepted finding | offscreen ignores per-object colour/transparency |
| R1-E6b | Q4 | low | edge r1 | accepted finding | offscreen draws no points / vertex-only shapes / datum planes |
| R1-B4 | — | medium (product risk, out of story) | blind r1 | deferred (user decision) | pending `Delete` transaction joins the next bracket; deferred-work entry |
| R1-B5 | — | finding (upstream) | blind r1 | tested | 26.3 corrupts multi-byte UTF-8 near 44.5/93.6 KB in saved XML; rollback reports it |
| R1-others | — | low | r1 | accepted/patched | see build report |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 2aaee610 | blind (opus/high), edge (opus/high), gap (sonnet/medium) — fresh subagents by builder-14-3b | 0 → 8 found, 7 patched unproven + E6 open | 0 | 1 high + 8 medium | 0 |
| r2 | 4495be7b | blind (opus/high), edge (opus/high), gap (sonnet/medium) — new subagents by builder-14-3b | 8 → 0 open product (E6 false on 26.3: App::Link has its own Shape, tests added; round-2 mediums patched, 3-line product patch + tests m8-m10; HIGH human-edit family accepted by the user, decision 18) | E2/E3, E5, B8, B11, B14, E11 (mutants m8-m10 and tests) | 2 HIGH (accepted by user) + mediums patched | 0 |
| red team | 4495be7b | redteam-14-3b (opus/high) | 0 product → 0 product; 2-3 test mediums (false pass) | — | RT-1, RT-2, N1 (medium test), RT-3..6 low | 0 |
| r3 | 36079e14 | builder-14-3b, triage-14-3b-r3.md (test-only + fail-closed helpers; no lens round, <60 lines) | 0 product; 3 test mediums → 0 | R3-1 (m11 red), R3-2/R3-3 (m2 red, 7 failures), R3-4 (3 tests) | 0 | 0 |
| UAT D-1 | 36079e14 | verifier-14-3b UAT TC-03-15 | 0 → 1 high (26.3 regression: negative point-to-point Distance silently accepted, centres collapse) | — | 1 high | 1 (26.3 solver behaviour) |
| r4 | f9f0ec30 | builder-14-3b-r4 (fresh); lenses skipped (input guard, <40 lines) | 1 → 0 (UAT rerun pending) | D-1: point-to-point and edge-length -5 refused, red on 36079e14; circle-to-circle stays signed (leader correction), test red on 03208e46 | 0 | 0 |
| UAT D-2 | f9f0ec30 | verifier-14-3b UAT TC-04-05 | 0 → 1 medium (profile sketch left visible; 26.3 fills closed sketches so a through hole looks closed) | — | 1 medium | 0 |
| r5 | f7cce5d1 | builder-14-3b-r5 (fresh); no lenses (small) | 1 → 0 (UAT rerun pending) | D-2: 4 infc tests red on f9f0ec30, green after; N-09 closed | 0 | 0 |
