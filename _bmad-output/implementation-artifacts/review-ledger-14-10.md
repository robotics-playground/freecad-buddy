# Story 14.10: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-10.md`. Source: `build-14-10.md`.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | — | medium/low | blind, edge, gap r1 | fixed-unproven (inside 42b8f25f) | 8 of 23 lens findings fixed; CI step order fixed (measurement runs last; no continue-on-error) |
| R1-deferred | — | low | r1 | deferred | phase-placement test; design-doc drift validation-harness-design §3.2/§3.3 |
| Base-stale-hash | Q5 | medium (pre-existing) | builder plan | fixed-unproven (9320c0a7 re-score) | at de7ce355 `ci-check G0` fails on stale `verify_export_step` (14.7b edited exports.py without a re-score) |
| RT-1 | Q3 | medium | redteam-14-10 | fixed-proven (verifier mutant a) | samples without host/op/fixture_sha256 count as basis mismatch, leg e passes (overhead.py:157-162,202-203) |
| RT-2 | Q5 | medium (pre-existing) | redteam-14-10 | fixed-proven (verifier mutant b; re-score byte-identical) | derive_verdict (contracts/report.py) not hashed for export/shape verifiers; a forced OK passes the pin |
| RT-3 | Q5 | low | redteam-14-10 | fixed-proven (verifier mutant c) | ci-check G0 checks only cited validators |
| RT-4 | Q1 | low | redteam-14-10 | accepted | collector can leak into an asyncio task / nested collect hides inner phases; no product caller of collect() |
| V-D1 | Q5 | low | verifier-14-10 | fixed-proven (verifier mutant d) | guard removed from a scorer: fcb-py exits rc 0 silently (flag-only _run_requested), no test catches it |
| User-provenance | Q2 | user item | builder | for the user at epic close | `overhead-reference.yaml` license_checked by claude-agent; the operator must confirm |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 42b8f25f | blind (opus/high), edge (opus/high), gap (sonnet/medium) — subagents by builder-14-10 | 0 → 0 (8 fixed, 2 deferred) | — | 23 | 0 |
| red team | 42b8f25f | redteam-14-10 (opus/high) PASS | 0 → 2 medium | n/NaN/negative/inf/bool fail; guard keeps rc and runs once; ci.yml order safe; offline hints for 16 tools | RT-1..RT-4 | 0 |
| verify | 42b8f25f | verifier-14-10 PASS (D1 low) | 0 → 0 | gates; falsification 6/7 red (D1 survived); 4 scorers NameError at base, run at head; overhead medians 8.3/7.6/7.3 ms (n=20 x3); temp budget pass/fail | D1 | 0 |
| r2 | 1eec59ae | builder-14-10, no lenses (harness only) | 2 medium → 0 (verifier pending) | RT-1, RT-2, RT-3, D1, ci.yml host pinned | 0 | 0 |
| verify 2 | 1eec59ae | verifier-14-10 PASS | 0 → 0 | mutants a-e red; registry 12/12; container re-score identical | 0 | 0 |
