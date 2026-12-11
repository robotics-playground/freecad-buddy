# Correct-course report — Epic 14 targets

Both changes applied. Approved by the user (decision log rows 2, 4). Nothing committed. No FreeCAD run.

## Files changed
- `_bmad-output/specs/spec-gui-responsiveness/SPEC.md` (CAP-1 success, CAP-5 intent, Success signal), `stories.yaml` (stories 1, 2, 7), `.memlog.md` (4 entries).
- `_bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/ARCHITECTURE-SPINE.md` (AD-5 Rule), `.memlog.md` (1 entry).
- Design docs: `design/verification-design.md:130`, `design/mcp-tools-design.md:109`, `design/data-contracts-design.md:80`.
- New: `_bmad-output/planning-artifacts/sprint-change-proposal-2026-12-09-epic14-targets.md` and `.html`.

## New clauses
- CAP-1: "`sketch_create` on the reference document copy is at least 50% faster than the baseline measured in the same container on the same FreeCAD build before the change (24.6 s -> about 11.4 s on the native 26.3 host)".
- AD-5: `verify_recompute` joins `verify_sketch` in the close-first list; "`verify_sketch` and `verify_recompute` keep `readOnlyHint: true` (AD-37) although they may commit the `close unverified` transaction, because the close settles only the agent's own earlier edits and the call queue serializes calls".

## Notes
- Spine `updated:` already `2026-12-09`; not changed.
- `integration-mcp-freecad.md` lists no close triggers; not edited.
- SPEC.md was edited line by line after memlog entries, not re-derived by a full render.
- Verified: grep shows no `9.3 s` or `1.9 s` target left in the SPEC folder. No conflict found.
