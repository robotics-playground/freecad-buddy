# Story 14.4 round 3: leader triage (red team)

Base: cc947cda. Report: `redteam-14-4.md` (no double apply found; GUI handshake mapping correct).

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R3-1 | red team RT-1 (high, Q2) | The headless `WorkerClient` (`src/freecad_buddy/hosts/headless/entry.py:117-127`) treats the new hello-timeout `bridge.busy` envelope as its own read timeout: `marshal_timeout: true`, `maybe_still_running`, session quarantine, `build_server` suspect mark, later `WORKER_CRASHED "restart host"` — though the call never reached the worker | Return an envelope whose `detail.code == "bridge.busy"` unchanged, before the quarantine branch. Test: a fake worker whose hello times out -> the headless front returns `bridge.busy` `started: false`, no quarantine, no suspect mark, and the next call works. Red on cc947cda. |
| R3-2 | red team RT-2/RT-3 (low, product) | An env `QueueLimit` or `ScriptExecMaxTimeout` above about 9.2e9 s gives `OverflowError` (lock acquire, socket settimeout): calls return `RECOMPUTE_ERROR` and `RpcClient.call` raises | Validate the settings with an upper bound that `threading.Lock.acquire` and `socket.settimeout` accept (for example the platform's `threading.TIMEOUT_MAX`); out of range = warning + default, like other invalid values. Test with a huge env value. |
| R3-3 | red team RT-5 (low) | The headless worker's log lines still double (no `propagate=False` there) | Apply the same logger setup in the worker; test (subprocess or handler count). |

## Not fixed, with the reason
- RT-4 (low, pre-existing): a call cancelled while queued is still sent after "Request cancelled" — handed to Story 14.5 (async dispatch and cancellation live there).
- RT-6 (low): a truly hung FreeCAD answers `bridge.busy` forever with no escalation — handed to Story 14.5 (progress/queued state can expose how long FreeCAD has not answered); note in its brief.

## After the fixes
Host gates in an export; targeted infc only if a FreeCAD-side file changes; no lens round if the product patch stays under ~60 lines. The verifier re-runs the headless sweeps and the affected tests.
