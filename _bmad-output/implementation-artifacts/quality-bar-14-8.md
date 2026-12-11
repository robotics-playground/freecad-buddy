# Story 14.8: quality bar

Base: 6c3425a7. Plan: builder-14-8 plan message (2026-12-11); spec `spec-14-8-*.md`.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | `document_batch` runs ordered typed steps as ONE AD-5 mutation: one gate, one snapshot, one undo step, one post_verify (unless batch `recompute: false`) | AD-36; mcp-tools-design §3.10 | infc test (undo list), audit |
| Q2 | A failing step rolls back the WHOLE batch with a sound proof and names the exact failing step as `failed_step` (index and tool); with batch `recompute: true` there is no suspect range; `suspect_steps` appears only when a deferred batch's inline close fails (then `failed_step` = last applied step); `failed_step: null` on pass | AD-36; AD-5; decision 45 | infc + host tests incl. RT-1..RT-5 |
| Q3 | Refused before start (`started: false`, nothing applied): `batch.name_collision` (a created name repeated in the batch or already an object Name) and `batch.invalid_step` (unknown or non-step tool, a step carrying `doc`/`confirm`/`recompute`, unknown or missing top-level keys) | AD-36; mcp-tools-design §3.10 | infc + external tests |
| Q4 | With batch `recompute: true`, after EVERY step the batch recomputes and runs that step's full post-verify (recompute check, validity, TNP audit against a baseline taken right before the step), like a chain of single calls; each step's block is in its `steps` entry; with batch `recompute: false` it behaves like a chain of deferred single calls (inline close before a geometry-reading step when stale; members join the unverified set; the later close checks them) | AD-36 as amended by decision 45; AD-5 | infc tests |
| Q5 | Run budget = sum of the step budgets (14.4 budget seam); an unknown step tool is `INVALID_INPUT` | AD-36; AD-27 | external test |
| Q6 | `preview_dry_run` works for a batch (diff and token); confirm applies | mcp-tools-design §3.10 | infc test |
| Q7 | CAP-6 (decision 46): a batch of N steps costs at most one single call plus 0.15 s per extra step, measured for N=4 and N=8 on the reference copy, n>=3 each, same container session | SPEC CAP-6 as decided by the user | timing evidence |
| Q8 | No re-entrant registry deadlock: steps that call `registry.with_document` inside a batch run without blocking (H1 lesson: never a second acquire of the non-reentrant lock) | decision 41 | infc test per such tool |
| Q9 | Additive contracts only; schemas regenerated and drift-clean; no new status | AD-17, AD-28 | `gen_schemas --check`, check_status_vocab |
| Q10 | Gates green: external in an export, full infc, both sweeps; UAT 4-step batch with one undo step, screenshot inspected, `verify_state` satisfied | ci.yml; CLAUDE.md §9 | counts; evidence |

Levels marked RUN: Unit (external), Integration (container infc), E2E (sweeps, timing), UAT (container GUI).
