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
