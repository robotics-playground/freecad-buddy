# Story 14.9: findings ledger

Quality bar: `_bmad-output/implementation-artifacts/quality-bar-14-9.md`. Source: `build-14-9.md`.

| Id | Q | Severity | Source | Status | Proof |
| --- | --- | --- | --- | --- | --- |
| R1-patched | — | medium/low | blind, edge, gap r1 | fixed-unproven (inside afdbe32f) | 15 of 21 lens findings patched (wiring tests, snapshot-path restore, tree-walk cost) |
| R1-deferred | — | low | r1 | deferred | real GuiSession checked only by manual UAT; a frozen object in error reads as error (AD-38) |
| L-freezed-error | Q1/Q6 | medium (leader) | builder report | fixed-proven (verifier: live query_object frozen; mutant red) | `query_object` reports a frozen object as error "Freezed"; AD-38 allows one detector only |
| CAP-7-call | Q9 | — | builder report | moved to 14.10 (decision 51) | typed fin change fails on the reference copy (seat_plug null shape); rollback ~190 s > 120 s budget |
| RT-1 | Q3 | low | redteam-14-9 | fixed-proven (live pick point kept) | GuiSession capture/restore drops the pick point (gui_session.py:32-35,:52) |
| RT-2 | Q1 | low | redteam-14-9 | fixed-proven (live text + detail.toggled) | partly applied freeze SPEC_FAILED text names only the refused objects (freeze.py:91-92,:166-180) |
| NR-1 | Q4 | high | redteam-14-9; reproduced live by verifier-14-9 | fixed-proven (verifier: live refusal, Cancel reverts, no Edit Pad step; mutant kills 2 tests) (e19151da: task_dialog_open() gate, INVALID_INPUT freeze.task_dialog_open started:false; external test red/green; live by verifier) | Std_ToggleFreeze books on the ACTIVE GUI doc; setActiveTransaction commits a booked transaction: a freeze during a human edit dialog may commit the human's edit (cf. decision 18) |
| SameDoc-edit | — | accepted | builder-14-9 (source reading) | accepted (decision 18) | a typed mutation on the SAME document as an open human task dialog commits the human's pending edit first (App/Document.cpp:411-412); same class as decision 18 |
| R1-doc | — | doc | builder | epic close | unfreeze joins the unverified set (no rebuild); a freeze adds no undo entry; a frozen fuse stays Up-to-date, not Touched |

## Rounds
| Round | Head | Lenses (session ids) | Open high + product medium: before → after | Closed with proof | New | Regressed |
| --- | --- | --- | --- | --- | --- | --- |
| r1 | 9ea1c0cc | blind (opus/high), edge (opus/high), gap (sonnet/medium) — subagents by builder-14-9 | 0 → 0 (15 patched, 2 deferred) | — | 21 | 0 |
| r2 | f370a670 | builder-14-9, no lenses (small) | 1 → 0 (verifier pending) | L-freezed-error: queries._status_string uses shim.is_frozen; other readers pinned | 0 | 0 |
| red team | f370a670 | redteam-14-9 (opus/high) PASS | 0 → 0 | D-4 only after proven rollback; Modified only cleared when false before; nothing on headless; one lock; one detector | RT-1, RT-2 low; NR-1 to live probe | 0 |
| r3 | a0119272 | builder-14-9, no lenses (small) | 0 → 0 | RT-1 pick point kept, RT-2 text + detail.toggled | 0 | 0 |
| verify | f370a670 | verifier-14-9 FAIL (NR-1 only) | 0 → 1 high | gates, 9/9 mutants, live rows 1-9, CAP-7 57.64 s -> 0.34 s, UAT 7/7 | NR-1 reproduced: freeze during a human task dialog commits the human's edit | 0 |
| r4 | ef60c1e4 | builder-14-9, no lenses (small) | 1 high → 0 (verifier pending) | NR-1 gate | 0 | 0 |
| verify 2 | ef60c1e4 | verifier-14-9 PASS | 0 → 0 | NR-1, RT-1, RT-2 live; gates; sweeps | 0 | 0 |
