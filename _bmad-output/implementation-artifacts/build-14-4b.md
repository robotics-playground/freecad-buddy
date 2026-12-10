# Build 14.4b: never run a bridge call nested on the GUI main thread

Branch `feat/gui-responsiveness-14-4b` from `6faad525`. Spec: `spec-14-4b-no-nested-bridge-call.md`. Quality bar: `quality-bar-14-4b.md`.

## Commits

- `b1e3d798` marshal refusal, listener envelope, pump queue, tests
- `72bb57ad` `script_exec` worker marshal mapped to `bridge.busy`; real pump class test
- `f8e7f985` pump keeps the queue after a failed call; listener busy is not a hung FreeCAD
- `2d5851f7` real pump test without `QCoreApplication`
- the commit that holds this file: spec and UAT evidence

## H1 red and green

`tests/infc/test_bridge_reentry.py::BridgeReentryTest` in the `fcb-desktop` container, FreeCAD 26.3, repo `src` (the runner removes the installed addon modules first).

- RED on `6faad525` source: the second call returns `TIMEOUT` (`marshal_timeout: true`); the loop thread stays stuck in the nested `document_list` after 20 s; FAIL in 26.8 s.
- GREEN: second call `bridge.busy`, `started: false`; the next call after the long one is `OK`; 0.9 s.
- `RealQtPumpTest`: RED without the pump change (`['outer-start', 'inner', 'outer-end']` with the `processEvents` form; the final test calls `customEvent` directly), GREEN with it.

## UAT (container GUI, reference COPY `copy.FCStd`)

`tests/uat/run/2026-12-11-s14-4b-uat/drive.py`, log `drive.log`, screenshot `after-run.png`.

- `feature_set_parameters` -> `TIMEOUT` at 125 s (`listener read timed out`).
- `document_list` at once -> `bridge.busy`, `started: false`, `earlier_call_running: true`. Seven polls, same answer.
- 209 s: `document_list` `OK`. Then `query_tree_summary` and `document_close` answered.
- Before the fix, the same sequence froze FreeCAD (`investigate-h1.md`).
- `cua-driver-docker`: `verify_state` on the FreeCAD window `satisfied` (window exists, menu `File` found); screenshot inspected: window drawn, menus and toolbars live, no document open (first-run welcome page). `healthz` shows `freecad_pid` 34429; no `Traceback` in `/tmp/freecad.log`.

## Gates

- ruff check and format on all touched files: clean.
- 5 scripts: `check_imports`, `check_skill_shape`, `check_status_vocab`, `check_provenance`, `gen_schemas --check`: OK.
- External, in a `git archive` export of `f8e7f985` (later commits touch only `tests/infc`): 2259 passed, 6 skipped, 15 failed. The 15 are the known host-environment failures (13 in `test_fcb_cua_wrapper.py`, 2 in `test_fcb_py_wrapper.py`, `plan-epic-14.md` Appendix A).
- Full infc in the container: 1643 tests, OK (skipped=1) (`infc-full-6.log`).
- `run_mcp_e2e.py` 29/29. `run_mcp_edge_cases.py` 14/14.

## Review (three lenses)

Blind Hunter (opus), Edge Cases Hunter (opus), Verification Gap Finder (sonnet). Triage in the spec. Patched: real-pump test, `script_exec` mapping, queue after a raising call, hung-hint wording and count, weak assertion, duplicate envelope, docstrings. Rejected: concurrent-caller race, audit verdict, richer refusal data, stub duplication. Deferred: nesting inside the user's own GUI pump.

## Verified and not verified

- Verified: the above, each from a run or a diff.
- Not verified: a call posted during a user-driven GUI pump; the real `processEvents` inside the real GUI during `openDocument` (the UAT run shows no freeze, but the refusal keeps the second call from being posted, so the pump queue is not reached in the GUI); a trace of the Qt pump with `QCoreApplication` (it crashes the offscreen render tests in the shared process).

## Smell check

Duplicated Code: the envelope duplicate found by review is fixed. Dead Code: none. Speculative Generality: none. Others: no.
