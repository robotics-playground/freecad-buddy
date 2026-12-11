# Story 14.9: quality bar

Base: d4c1351a. Plan: builder-14-9 plan message (2026-12-11); spec `spec-14-9-feature-freeze.md`.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | `feature_freeze` / `feature_unfreeze` drive `Std_ToggleFreeze` once on exactly the named objects whose state differs; state comes from the one shim probe (`getStatusString()=="Freezed"`); an object in error is reported `state: error` with its text and never toggled; an unknown name is `INVALID_INPUT` | AD-38; mcp-tools-design §3.11 | external fakes + infc |
| Q2 | Idempotent: a call where no state differs runs no command, returns `toggled: false` for each object, and adds no undo entry | AD-38 | external + infc + UAT |
| Q3 | The human's selection (all documents) is restored after the call, also when the call raises; `Std_ToggleFreeze` never toggles an object in another document | AD-38; Gui/Command.cpp:717-753 | external (order, raise) + UAT |
| Q4 | Outside the AD-5 bracket: one audit pair, no snapshot, no post-verify; never a batch step or a preview operation; `document_undo` does not revert the freeze; no stray undo entry beyond FreeCAD's own `Toggle freeze` | AD-38; AD-5; AD-36 | external + container probe |
| Q5 | GUI host only: absent from headless `tools/list` (H1 front and sweeps), present on the GUI proxy | AD-38 | external registry tests + headless sweep |
| Q6 | Result lists every frozen object of the document (`frozen`); `verify_*` / `export_*` warn `stale.frozen` after a real freeze; the freeze survives save and reopen | AD-38; 14.7b | infc + UAT |
| Q7 | Unfreeze (decision 50): unfrozen objects join the unverified set and are listed in `unverified`; the next recomputing call's close rebuilds and verifies them once; the tool description says so | AD-38 as amended by decision 50; AD-5 close | external + infc |
| Q8 | D-4: after a PROVEN rollback, the bridge restores the human's selection and clears the modified flag when the document was unmodified before; tree expansion and scroll are restored only if the probe confirms the cause and the change stays small (decision 50); never on an unproven rollback | deferred-work D-4; decision 50 | external fake port + UAT TC-16-04 re-run |
| Q9 | CAP-7: with the heavy fuse frozen, a fin parameter change does not rebuild it (stays touched, shape entry unchanged) and the frozen median is <= 40 % of the unfrozen median, n=3 each, same session, reference copy | SPEC CAP-7; decision 50 | timing evidence |
| Q10 | Additive contracts only; schemas regenerated and drift-clean; no new status; Clean Architecture import rule holds | AD-17, AD-28, AD-1 | `gen_schemas --check`, check_status_vocab, check_imports |
| Q11 | Gates green: external in an export, full infc, both sweeps; UAT TC-19 cases plus TC-16-04, screenshots inspected, `verify_state` satisfied | ci.yml; CLAUDE.md §9 | counts; evidence |

Levels marked RUN: Unit (external), Integration (container infc), E2E (sweeps, timing), UAT (container GUI).
