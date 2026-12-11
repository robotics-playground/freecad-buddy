# Story 14.4b: quality bar

Base: 6faad525. Plan: builder-14-4b plan message (2026-12-11); spec `spec-14-4b-no-nested-bridge-call.md`. Source: `investigate-h1.md`, decision 41.

| Q | Criterion | Source | Checked by |
| --- | --- | --- | --- |
| Q1 | H1 is gone: a long mutation whose restore pumps Qt events, with a second call arriving during it, never freezes FreeCAD; the second call is refused or queued; after the long call ends, the next call is OK | decision 41; investigate-h1.md | infc test (bounded; RED on 6faad525, GREEN after); UAT with the investigation repro on the reference copy |
| Q2 | While a timed-out call still runs on the main thread, the marshal submits no new call; the listener answers `TIMEOUT`, `detail.code` `bridge.busy`, `detail.data.started: false`, with a message that an earlier call is still running; calls are accepted again when it ends | AD-27; AD-17 | external marshal/listener tests |
| Q3 | The pump never runs a `_CallEvent` nested: one arriving during a running call is queued and runs after the outer call returns, in order; the running flag resets after an exception | AD-27 one call at a time | external pump test with a fake QtCore |
| Q4 | No `RLock`; no new status member; the refused call writes its audit pair and sets no suspect mark | AD-17; audit contract | tests; grep |
| Q5 | 14.4/14.5 behaviour unchanged: proxy envelopes, per-call budgets, progress ticks, hung hint (3 consecutive busy) | AD-27 | existing tests + one new proxy-count test |
| Q6 | Gates green: external in an export, 5 scripts checks, full infc, both sweeps | ci.yml | counts |
| Q7 | No FreeCAD on the host; reference original never opened; no py-spy | user rule; permission denial | verifier |

Levels marked RUN: Unit (external), Integration (container infc repro), E2E (sweeps), UAT (repro through the GUI bridge + screenshot).
