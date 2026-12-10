# Story 14.7a: quality bar

Base: f57cd343. Plan: builder-14-7 plan message (2026-12-10). Split per decision 38: 14.7a = contract, unverified set, close, short bracket, `recompute` param, reads-geometry flag, close sites, refusal, frozen-not-error, schemas; 14.7b = stale warnings.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | All 24 typed mutating tools accept `recompute: false` (default true; schema updated); a `recompute: false` edit commits with a deferred `post_verify`: `deferred: true`, `not_measured` checks, the unrun TNP audit, `recompute_clean: true`, `passed: true`; additive only (no `fcb.mutation/3`) | AD-5; data-contracts §9.3; AD-28 | infc + external contract tests; `gen_schemas --check` |
| Q2 | Per-document unverified set keyed by handle, seeded from objects saved as Touched on `document_open`, re-seeded by `document_undo`; results carry `unverified` and `frozen` | AD-5 | infc tests |
| Q3 | CAP-5: three `recompute: false` edits followed by a recomputing edit run exactly ONE `close unverified` transaction that passes (visible as one undo step) before the recomputing edit's gate fingerprint | SPEC CAP-5; AD-5 | infc test; UAT undo list |
| Q4 | The close runs before every recomputing mutation, `verify_sketch`, `verify_recompute`, a recomputing `script_exec`, `document_recompute`, and a `recompute: false` op whose tool reads geometry; it commits on pass AND on fail | AD-5; decision 4 | infc tests per site |
| Q5 | A failing close refuses with `RECOMPUTE_ERROR`, `detail.code` `unverified.close_failed`, `detail.data.started: false`; the requested op never runs | AD-5; SPEC CAP-5 | infc test; UAT |
| Q6 | A failing `recompute: false` edit aborts without recompute and proves rollback by digest equality (`fresh=True`); this holds for a deferred dress-up op that recomputes inside its op (epic-13 retro A4) | AD-5; plan §5 A4 | infc tests incl. deferred fillet |
| Q7 | Every typed mutating tool declares a reads-geometry flag in one table; a test fails when a tool is undeclared; a tool is True when ANY parameter form reads existing geometry (faces, edges, shapes, up-to references) | epic context seam; AD-36 dependency | external test; per-tool list in the report with the code reason |
| Q8 | One frozen detector (`getStatusString() == "Freezed"`); the close skips frozen objects; a frozen Touched object is not an error in BOTH `_RECOMPUTE_ERROR_STATES` copies (`documents.py`, `verify.py`) | AD-5; decision 7 | infc test with a `Freeze="1"` fixture |
| Q9 | No new status member; JSON Schemas regenerated and drift-clean; DW-9 not worse | AD-17, AD-28 | check_status_vocab, gen_schemas --check |
| Q10 | Host gates (external in an export), full in-FreeCAD suite, both sweeps green | ci.yml | counts |
| Q11 | UAT: CAP-5 sequence, failing close refusal, failing deferred edit rollback, screenshots inspected, `verify_state` satisfied | CLAUDE.md §9 | evidence |

Levels marked RUN: Unit (external), Integration (container infc), E2E (sweeps), UAT (container GUI).
