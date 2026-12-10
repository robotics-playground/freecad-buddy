---
title: 'Story 14.7a: recompute:false edits, the unverified set and the automatic close'
type: 'feature'
created: '2026-12-10'
status: 'done'
baseline_commit: 'f57cd34388eb6c6f3714f8b575777737af49a750'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/implementation-artifacts/quality-bar-14-7a.md'
  - '{project-root}/_bmad-output/implementation-artifacts/epic-14-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Every typed edit recomputes the whole document, so a chain of edits on a heavy document is slow. CAP-5 lets the agent chain edits with `recompute: false`, but the bridge must still verify them before any later recompute.

**Approach:** Typed mutating tools accept `recompute` (default true). A `recompute: false` edit commits with a deferred `post_verify` and joins a per-document unverified set. A `close unverified` transaction (recompute plus full post-verify, committed on pass and on fail) runs before every later recompute path. A failing close refuses the requested call with `unverified.close_failed`.

## Boundaries & Constraints

**Always:** Spine AD-5, AD-17, AD-28 win over the design docs; code wins over docs (report mismatches). Additive wire change only (`deferred`, `unverified`, `frozen`); no `fcb.mutation/3`; no new status member. One frozen detector `shim.is_frozen` (`getStatusString() == "Freezed"`). One reads-geometry declaration table for all 24 typed mutating tools; a tool is True when any parameter form reads existing geometry; doubt means True. The close runs before the gate fingerprint. `verify_sketch` and `verify_recompute` keep `readOnlyHint` true. Both `_RECOMPUTE_ERROR_STATES` copies stop treating a frozen Touched object as an error. Regenerate and drift-check JSON Schemas; DW-9 must not get worse.

**Never:** Stale warnings `stale.unverified` / `stale.frozen` (Story 14.7b). Splitting `features.py` (decision 37). `document_batch` and `feature_freeze` (14.8, 14.9). Editing design docs, `CLAUDE.md`, `sprint-status.yaml`. A recompute inside a failing `recompute: false` abort.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Deferred edit | `recompute: false`, op ok | commit; `post_verify.deferred: true`, `passed: true`; objects join the set; result lists `unverified` | N/A |
| CAP-5 chain | 3 deferred edits, then a recomputing edit | one `close unverified` transaction passes, set empties, then the edit runs | N/A |
| Failing close | set member invalid at close | `RECOMPUTE_ERROR`, `detail.code` `unverified.close_failed`, `detail.data.started: false`, objects listed; op never runs; set kept; close transaction stays in undo | nothing rolled back |
| Failing deferred edit | op raises with `recompute: false` | abort with no recompute; rollback proven by digest equality (`fresh=True`); snapshot restore only on mismatch | status from existing mapping |
| Reads-geometry deferred op | flag True, set not empty | close runs first | as failing close |
| Frozen Touched | `Freeze="1"` object left Touched | not an error in `document_recompute`, `verify_recompute`, close; stays in set | N/A |
| Undo | `document_undo` | re-seeds set from Touched objects; no close | N/A |
| Open | file saved with Touched objects | set seeded with them | N/A |

</frozen-after-approval>

## Code Map

- `usecases/transaction.py` -- `_bracket` (`:684`): add deferred branch; `post_verify` `:240`; `_unrun_tnp_audit`; `_prove_rollback`
- `usecases/documents.py` -- `DocumentRegistry` owns the set; `document_open`, `document_recompute`, `document_undo`; `_RECOMPUTE_ERROR_STATES`
- `usecases/verify.py` -- second `_RECOMPUTE_ERROR_STATES`; close before `verify_sketch` `:456` and `verify_recompute` `:565`
- `usecases/script_exec.py` -- close before the recomputing bracket (`:298`); result fields
- `usecases/features.py`, `usecases/sketches.py` -- `_feature_mutation`, `_sketch_mutation`: close before `gate_mutation`; thread `recompute` into `run_mutation`; each of 24 tools takes `recompute`
- `usecases/shim.py` -- `is_frozen`, `frozen_objects`
- `hosts/tool_catalog.py` -- `recompute` in schemas; reads-geometry table
- `contracts/mutation.py`, `contracts/jsonschema/` -- additive fields; `scripts/gen_schemas.py`

## Tasks & Acceptance

**Execution:**
- [ ] `usecases/shim.py` -- `is_frozen`, `frozen_objects` -- one detector
- [ ] `contracts/*` -- `deferred`, `unverified`, `frozen`; regenerate schemas
- [ ] `usecases/documents.py`, `usecases/verify.py` -- set, seed, re-seed, close, frozen-aware error states
- [ ] `usecases/transaction.py` -- deferred bracket
- [ ] `usecases/features.py`, `usecases/sketches.py`, `hosts/tool_catalog.py` -- param, flag table, close before gate
- [ ] `usecases/script_exec.py`, `usecases/verify.py` -- close sites
- [ ] tests: external + infc per quality-bar Q1–Q9
- [ ] UAT in container (Q11), report `build-14-7.md`

**Acceptance Criteria:**
- Given three `recompute: false` edits, when a recomputing edit runs, then exactly one passing `close unverified` transaction precedes it.
- Given a failing close, when any close site is reached, then `unverified.close_failed` with `started: false` and nothing runs.
- Given a failing `recompute: false` edit, then rollback is digest-equal with no recompute.

## Implementation Notes

(Stories 14.7b: stale warnings, separate story.)

## Verification

**Commands:**
- `uv run ruff check <files>`; five `scripts/check_*.py` and `gen_schemas.py --check`; external tests in an export; infc and sweeps in the container.

## Review Triage Log

See `build-14-7.md` (Review ledger).
