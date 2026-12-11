# Story 14.9: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-9.md`. Source: `build-14-9.md`.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | — | medium/low | blind, edge, gap r1 | fixed-unproven (inside afdbe32f) | 15 of 21 lens findings patched (wiring tests, snapshot-path restore, tree-walk cost) |
| R1-deferred | — | low | r1 | deferred | real GuiSession checked only by manual UAT; a frozen object in error reads as error (AD-38) |
| L-freezed-error | Q1/Q6 | medium (leader) | builder report | fixed-unproven (ea7c5da8; FrozenReadersTest red/green) | `query_object` reports a frozen object as error "Freezed"; AD-38 allows one detector only |
| CAP-7-call | Q9 | — | builder report | moved to 14.10 (decision 51) | typed fin change fails on the reference copy (seat_plug null shape); rollback ~190 s > 120 s budget |
| R1-doc | — | doc | builder | epic close | unfreeze joins the unverified set (no rebuild); a freeze adds no undo entry; a frozen fuse stays Up-to-date, not Touched |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 9ea1c0cc | blind (opus/high), edge (opus/high), gap (sonnet/medium) — subagents by builder-14-9 | 0 → 0 (15 patched, 2 deferred) | — | 21 | 0 |
| r2 | f370a670 | builder-14-9, no lenses (small) | 1 → 0 (verifier pending) | L-freezed-error: queries._status_string uses shim.is_frozen; other readers pinned | 0 | 0 |
