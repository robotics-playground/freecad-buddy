# Sprint Change Proposal — Epic 14 targets (2026-12-09)

Status: **APPROVED by the user.** Decision log `_bmad-output/implementation-artifacts/epic-14-decisions.md` rows 2 and 4. Applied by the correct-course agent. Scope: Minor (text edits only, no code). Not committed; the leader commits.

## 1. Issue summary

Two contract points block Epic 14 stories.

- **A. CAP-1 target.** SPEC says `sketch_create` must take ≤ 9.3 s (from 24.6 s). The research reached 9.3 s with a mass-properties skip. The SPEC non-goal "Lazy mass properties in the fingerprint" and spine AD-6 reject that skip. Evidence: `plan-epic-14.md` row B1, Q1. The 24.6 s baseline also came from the native host, not the `fcb-desktop` container.
- **B. AD-5 close list.** `verify_recompute` calls `document.recompute()` outside `run_mutation` (`src/freecad_buddy/usecases/verify.py:536`: `document.recompute()`). AD-5 lists `verify_sketch` but not `verify_recompute` for the close-before-recompute. An unverified edit then gets rebuilt with no check. Evidence: `plan-epic-14.md` row B4, Q3.

## 2. Impact

- Epics: Epic 14 only. Stories 1, 2 (target text) and 7 (trigger list) change text. CAP ids unchanged.
- Architecture: spine AD-5 Rule amended in place. AD ids stable. No new AD.
- Code, tests: none changed here. Story 7 builder adds the `verify_recompute` close.
- Contracts: additive only (AD-28). `readOnlyHint` stays `true` for both verify tools.

## 3. Recommended approach

Direct adjustment. Smallest text edit per file. Each edit logged in a memlog, then re-derived.

## 4. Change proposals (OLD → NEW)

### Change A — CAP-1 relative target (approved, row 2)

| # | File | OLD | NEW |
| --- | --- | --- | --- |
| 1 | `_bmad-output/specs/spec-gui-responsiveness/SPEC.md:27` CAP-1 success | `takes ≤ 9.3 s headless on 26.3 (from 24.6 s)` | `is at least 50% faster than the baseline measured in the same container on the same FreeCAD build before the change (24.6 s -> about 11.4 s on the native 26.3 host)` |
| 2 | `SPEC.md:65` Success signal | `costs ≤ 9.3 s (from 24.6 s)` | `costs at least 50% less than the baseline measured in the same container before the change` |
| 3 | `stories.yaml` story "1" `invoke_dev_with` | `Measured target: snapshot 4.7-7.4 s -> about 1.9 s` | `Measure the snapshot phase before and after in the fcb-desktop container, never on the host` |
| 4 | `stories.yaml:21-23` story "2" `invoke_dev_with` | `cached fingerprint 3.8 s -> about 0 s; sketch_create 24.6 s -> <= 9.3 s` | `Measure ... before and after in the fcb-desktop container, never on the host: sketch_create at least 50% faster than the same-container baseline` |

Reason: the 9.3 s figure rests on a rejected shortcut. A ratio on one container and one build is testable and fair.

### Change B — AD-5 close list (approved, row 4)

| # | File | OLD | NEW |
| --- | --- | --- | --- |
| 5 | `ARCHITECTURE-SPINE.md:77` AD-5 Rule | `runs the close first (\`verify_sketch\`, and the \`script_exec\` bracket` | `runs the close first (\`verify_sketch\`, \`verify_recompute\`, and the \`script_exec\` bracket` |
| 6 | `ARCHITECTURE-SPINE.md:77` AD-5 Rule | `(a failed close ... the check does not run), except` | adds: `\`verify_sketch\` and \`verify_recompute\` keep \`readOnlyHint: true\` (AD-37) although they may commit the \`close unverified\` transaction, because the close settles only the agent's own earlier edits and the call queue serializes calls` |
| 7 | `design/verification-design.md:130` §1.4 item 4 | list names `verify_sketch` | adds `verify_recompute` and the `readOnlyHint` clause |
| 8 | `design/mcp-tools-design.md:109` §1.4 | names only the `script_exec` bracket | adds `verify_sketch`, `verify_recompute`, the `readOnlyHint` clause |
| 9 | `design/data-contracts-design.md:80` | `before \`verify_sketch\`, or before` | `before \`verify_sketch\` or \`verify_recompute\`, or before` |
| 10 | `SPEC.md:38` CAP-5 intent | `before any later recompute (AD-5 ...)` | adds `including \`verify_sketch\` and \`verify_recompute\`, which keep \`readOnlyHint: true\`` (AD-37) |
| 11 | `stories.yaml:76` story "7" description | `verify_sketch and document_recompute` | `verify_sketch, verify_recompute and document_recompute` |

Reason: `verify_recompute` rebuilds objects outside `run_mutation`. Without the close, unverified edits get rebuilt with no check. AD-37 maps `readOnlyHint` to `ToolSpec.mutating`, not to "never commits"; the close only settles earlier agent edits.

`integration-mcp-freecad.md` lists no close triggers. No edit there. Spine `updated:` already `2026-12-09`.

## 5. Implementation handoff

Minor. Story 1 and 2 builders use the relative target. Story 7 builder adds the `verify_recompute` close in `usecases/verify.py` and tests it. Leader commits the edits.

## 6. Conflicts found

None. Component-design.md:39 and mcp-tools-design.md:171 list `verify_recompute` as a tool only; no close list there.
