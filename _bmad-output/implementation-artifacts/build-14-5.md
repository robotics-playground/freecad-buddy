# Build 14.5: progress notifications while a call is queued or running

Branch `feat/gui-responsiveness-14-5` from 59be8721. Commits: 7911aa4c (feature), dbe98e70 (review fixes), 816c28c9 (suspect mark inside the queue lock), e4eedd1e (cancel fix from round 2), and records.
Spec: `spec-14-5-progress-notifications.md`. Quality bar: `quality-bar-14-5.md`.

## What changed
- `adapters/call_progress.py` (new): `CallProgress`, `dispatch_with_progress`, `dispatch_tool_call`, `progress_target`, `PROGRESS_INTERVAL_S = 5.0`. Ticks `"queued, N s elapsed"` / `"running, N s elapsed"` only with a `progressToken`; `related_request_id` set; a failed send is logged and the ticker stops.
- `hosts/rpc_proxy.py` `CallQueue`: wait in 0.1 s slices, cancel flag checked while waiting and after the turn (RT-4); `before_send` check at the turn; marks `running`; after 3 handshake `bridge.busy` results in a row the message adds "FreeCAD may be hung, or busy with an earlier call; restart it if this continues" (RT-6, no new status or code; reset on any other result).
- `gui_external/entry.py` and `adapters/mcp_server.py` (headless `build_server`): both use `dispatch_tool_call`. Headless is now async through the 14.4 queue: a second call is refused `bridge.busy` `started: false`.
- `scripts/automation/mcp_cache_proxy.py`: forwards progress with the downstream token; no token, nothing forwarded.
- Tests: `test_call_progress.py`, `test_run_read_margin.py` (GUI 5.0, headless 0.0), additions to `test_mcp_cache_proxy.py`, `fake_mcp_upstream.py`.

## Behaviour to know
- A call cancelled while RUNNING keeps running in FreeCAD, holds the queue until it ends, and may still apply. The thread is not abandoned (review lenses: abandoning lost the headless audit pair and suspect mark and let shutdown kill the worker mid-call). Test: next call waits, never overlaps.
- Audit/suspect edge (headless): calls now overlap. Closed: the queue runs `before_send` (suspect check) at a call's turn, and a call that ends in a marshal timeout records its suspect mark through `after_send` before it releases the queue lock. Test: a timed-out mutation followed by a queued mutation on the same document is refused as suspect and never sent.
- RT-6: elapsed seconds in progress, plus the hung hint. Further escalation (for example an operator notice or auto-restart) left to the leader.
- Queue limit clock starts when the call gets a worker thread (anyio default 40 threads); more than 40 concurrent calls could wait up to about 2x the limit. Not changed.

## Evidence
- External in `git archive` export: 15 failed (all `test_fcb_cua_wrapper`/`test_fcb_py_wrapper` mapfile, host-only), 2212 passed, 6 skipped. ruff clean on my files; check_imports, check_status_vocab, gen_schemas --check, check_provenance, check_skill_shape OK.
- infc in container: 1604 tests OK (skipped=1), twice (before and after review fixes).
- `run_mcp_e2e.py` 29/29, `run_mcp_edge_cases.py` 14/14 (after final rebuild).
- CAP-2 UAT, real Claude Code 2.1.318 `claude -p`, container FreeCAD 26.3, 40 s `script_exec`. Claude Code 2.1.318 aborts silent calls only when `CLAUDE_CODE_MCP_TOOL_IDLE_TIMEOUT=30000` is set (default run: no abort, with or without progress). With it set:
  - Old relay (59be8721) to the proxy: aborted at 30 s, `sent no response or progress for 30s` (`idle-relay-old.txt`).
  - Fixed relay to the proxy: `OK` after 40 s (`idle-relay-fixed2.txt`).
  - Claude Code straight to the container proxy URL: `OK` after 40 s (`idle-http2.txt`).
  - Fake HTTP server control: no progress aborts at 30 s, progress every 5 s completes.
  - Raw MCP client with a token, two concurrent calls (`raw-ticks.txt`): A `running, 5 s` at 5.0 s and 10.0 s; B `queued, 5 s` at 6.0 s and 10 s; both OK at 12.1 s; the call without a token got no tick.
  - Captures: `tests/uat/run/2026-12-10-s14-5-capture/` (no key, token or secret in any config or log). MCP configs lived in the scratchpad only.
- Review lenses (Blind Hunter opus high, Edge Cases Hunter opus high, Verification Gap Finder sonnet medium): fixed headless cancel bookkeeping, suspect race, unwrapped dispatch errors, ContextVar reset, unused parameter, test isolation, softened hung text; added tests for the token guard, 5 s default, relay send failure, fail-fast stop test.

## Round 2 (new lenses on 7911aa4c..816c28c9: Blind Hunter opus high, Edge Cases Hunter opus high, Verification Gap Finder sonnet medium)
- CRITICAL, found by Edge Cases Hunter in my round-1 fix: a client cancel made the handler return normally after the SDK had already answered, so the SDK asserted "Request already responded to" and ended the session. Fixed in e4eedd1e: `surface_cancel()` raises the cancel after the bookkeeping in both fronts. Tests cancel a queued and a running call through a real SDK session (`CancelledNotification`) for both servers and check the session stays alive. Live on the container: a cancelled queued call never ran, the long call finished OK, the session stayed alive.
- Suspect mark and clear now run under the queue lock (`after_send`/`_note_answer`); test: timed-out mutation then queued mutation is refused, never sent.
- Added tests: send attempts stop after one failure, relay passes `related_request_id`, queue cancel at the turn, strengthened audit test, fail-fast stop test.
- Accepted: shutdown of the headless front waits up to a running call's budget (not abandoned); `after_send` exceptions are not caught (the hooks are trivial); the post-acquire cancel race is best effort.
- Final gates at e4eedd1e: external export 15 failed (mapfile, known) / 2218 passed; infc 1604 OK; e2e 29/29; edge 14/14; ruff and 5 scripts OK.

## Not fixed (reported)
- Relay does not send `notifications/cancelled` upstream (SDK `send_request` does not), so through the UAT relay a client cancel of a queued call still reaches FreeCAD later. Direct clients are covered. Relay is test tooling.
- Relay progress callback blocks the upstream receive loop while the downstream write blocks; relay sends no tick while it connects or retries (up to about 20 s).
- Counter for the hung hint has no time window.
- Design docs not edited. Doc mismatch: none found; integration §2.4 matches the code.

## Smell check
Dead Code: removed unused `interval_s`/abandon option. Speculative Generality: `before_send` has one caller (needed for the suspect race). Message Chains, others: none.

## Round 4 (test-only, `triage-14-5-r4.md`)
- R4-1: `_cancel_after_loop_turns` in `tests/external/test_call_progress.py` takes a call spec and returns the last audit verdict. The headless sweep runs for `script_exec` and for `document_object_delete` `{"doc": "A", "objects": ["Box"]}`. For every turn where the call was sent, it asserts two audit lines and an `after` `verify_verdict` of `OK`.
- R4-2: `test_Should_not_send_When_the_cancel_lands_between_the_turn_and_the_send` replaces `CallQueue._wait_for_turn` with a fake that takes the lock, sets the cancel flag and returns `True`. The call is never sent and the answer is the "cancelled" `bridge.busy`.
- Proof in an export of 4408d600 (mutant applied in the export only; head: 27 passed):
  - R1 (swallow removed): RED, both sweep params fail (2 failed, 25 passed).
  - R1b (swallow always re-raises): RED, both sweep params fail (2 failed, 25 passed).
  - M5c (post-acquire cancel check removed): RED, the new queue test fails (1 failed, 26 passed).
- External suite in the export: 15 failed (mapfile, Appendix A), 2222 passed, 6 skipped.
- No file under `src/` or `scripts/` changed.
