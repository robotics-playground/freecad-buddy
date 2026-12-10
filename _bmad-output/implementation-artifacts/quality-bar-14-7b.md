# Story 14.7b: quality bar

Base: 2c0e4040. Plan: builder-14-7b plan message (2026-12-11); spec `spec-14-7b-stale-shape-warnings.md`.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | `verify_shape`, `verify_sketch`, `verify_recompute`, `export_step`/`_stl`/`_3mf`, `verify_export_step`/`_stl`/`_3mf` (on the objects the export recorded) and `query_object`, `query_mass_properties`, `query_section`, `query_interference` add a `stale.unverified` warning when an object they measure or write, or any object in its `OutListRecursive`, is in the document's unverified set | AD-5; mcp-tools-design §5; decision 38 | infc tests per tool family |
| Q2 | The same tools add `stale.frozen` for a frozen object in that scope; an object that is both unverified and frozen gets both warnings | AD-5; leader decision (plan C) | infc test with a `Freeze="1"` fixture |
| Q3 | No warning for an unrelated unverified object, and none after the close | AD-5 scope | infc tests |
| Q4 | Warnings name the objects (sorted), use the existing warning shape, and never change status, verdict or `passed` of the result | data-contracts §5.2; AD-28 additive | tests; schema check |
| Q5 | No new status; schemas regenerated only if a contract changes, drift-clean; tool output schemas stay additive | AD-17, AD-28 | `gen_schemas --check`, check_status_vocab |
| Q6 | Gates green: external in an export, full infc, both sweeps | ci.yml | counts |
| Q7 | UAT: deferred edit, then `export_step` and `verify_shape` show `stale.unverified`; screenshot inspected; `verify_state` satisfied | CLAUDE.md §9 | evidence |

Levels marked RUN: Unit (external), Integration (container infc), E2E (sweeps), UAT (container GUI).
