# Adversarial Review — Spine update 2026-12-09

Target: `ARCHITECTURE-SPINE.md` (`updated: '2026-12-09'`, 541 lines, 37 ADs).
Scope: the 2026-12-09 changes — AD-4 (`timeout_s`), AD-5 (snapshot format, `recompute: false`, unverified set, batch as one mutation), AD-6 (`App::Link` cache), AD-11 (26.3 only), AD-24 (overhead budget), AD-27 (queue limit vs run limit, `bridge.busy`, progress), AD-36 (batch), AD-37 (proxy read cache), AD-38 (freeze) — and how they interact with the rest of the spine.

Method: build pairs of units, one level below the spine. Each unit obeys every AD to the letter. The pair still builds an incompatible system. Each pair is a hole. Each hole gets a proposed rule, in text ready to paste.

Evidence: current source under `src/freecad_buddy/` and the FreeCAD checkout under `docs/references/FreeCAD/` (tag `weekly-2026.12.09`, the development line, not the 26.3 release — see H17).

Severity:

- **CRITICAL** — the built system reports a wrong state as proven, applies a mutation twice, or the AD cannot be built as written.
- **HIGH** — silent wrong result, or two implementers certain to diverge on a common path.
- **MEDIUM** — divergence on a less common path, or a wrong result that some other check catches.
- **LOW** — cosmetic or operator-config drift.

---

## Summary

| # | Severity | Units in conflict | ADs | One-line hole |
| --- | --- | --- | --- | --- |
| H1 | CRITICAL | `recompute:false` mutation × next recomputing mutation / `document_undo` | AD-5, AD-6, AD-7, AD-25 | Unverified objects rebuild inside the next op's bracket: wrong `changed`, false TNP flags, rollback proof fails, snapshot restore wipes the undo the agent is told it owns |
| H2 | CRITICAL | Listener queue limit × Qt pump | AD-27, AD-2 | `bridge.busy` + `started:false` returned while the posted call is still in the Qt queue; it runs later; caller "may send it again" → double apply |
| H3 | CRITICAL | AD-37 read cache × AD-27 recovery read | AD-37, AD-27 | Recovery `query_*` after a `TIMEOUT` is answered from the pre-timeout cache; agent concludes "did not commit" and re-sends |
| H4 | CRITICAL | Proxy counter read × AD-26 single session / sequential listener | AD-37, AD-26, AD-2 | The 0.2 s counter read has no legal channel: the session connection is blocked by the in-flight call and a second connection is refused |
| H5 | HIGH | `script_exec` `timeout_s` × proxy/front timers | AD-4, AD-27 | Per-call budget up to 600 s; proxy read timeout is fixed 130 s, headless front uses static catalog budget → spurious `TIMEOUT`/`WORKER_CRASHED` |
| H6 | HIGH | Counter table × document identity (handle, `Name`, snapshot restore, GUI close) | AD-37, AD-20, AD-5, AD-2 | Counter keyed by `Name` resets on restore (new `Name`) or on `Unnamed` reuse; listener thread cannot read `doc.Name` off-thread; `document_list` has no counter |
| H7 | HIGH | Cache fill × concurrent change; cached envelope × per-call rendering and framing | AD-37, AD-32, Numbers convention | Entry stored under a counter sampled after the read; cached text keeps old rounding and a `checked:"computed"` framing block |
| H8 | HIGH | Cache in shared `build_proxy_registry` × headless host | AD-37, AD-2 | Headless front uses the same registry; no observer exists there |
| H9 | HIGH | `feature_freeze` via `Std_ToggleFreeze` × AD-5 / AD-20 / AD-33 | AD-38, AD-5, AD-20 | The command toggles (freezes→unfreezes), acts on the human's selection, and opens its own transaction |
| H10 | HIGH | Freeze state × rollback proof / undo / batch | AD-38, AD-5, AD-36 | Freeze is a status bit, not a property: abort and undo do not restore it; a failed batch reports `rolled_back_verified` with a leaked freeze |
| H11 | HIGH | Unverified set × frozen objects × export/verify | AD-5, AD-38, AD-9 | `document_recompute` clears a frozen object it never rebuilt; exports warn on frozen but not on unverified stale shapes |
| H12 | HIGH | Unverified set owner × document lifecycle | AD-5, AD-20, AD-25 | No key, no seed on open, no rule on undo; a reopened file with `Touched="1"` objects reports an empty set |
| H13 | HIGH | AD-6 link entry reuse × fingerprint pass order and link properties | AD-6 | Link sorted before its target compares against the previous pass; key omits `LinkTransform`, arrays, subnames, cross-document targets |
| H14 | HIGH | Batch step contract × typed tool wrappers | AD-36, AD-5, AD-7, AD-10, AD-20 | Step schema includes `doc`, `confirm`, `recompute`; per-step references lost after intermediate recompute; fixed budget |
| H15 | MEDIUM | AD-38 ReadOnly probe × AD-7 Layer 0 `getStatusString()` | AD-38, AD-7 | Python already exposes `"Freezed"`; two detectors exist; probe has false negatives; detection must run headless too |
| H16 | MEDIUM | Progress reporter (proxy) × queue owner (listener); quarantine × `bridge.busy` | AD-27 | Proxy cannot know "queued" vs "running" inside FreeCAD; GUI quarantine is a per-doc suspect mark, headless is session-wide |
| H17 | HIGH | UAT container (FreeCAD 1.1.4) × AD-11 (26.3 only) | AD-11, AD-24 | UAT gate runs an unsupported build that cannot load 26.3 fixtures; source checkout is the weekly line |
| H18 | MEDIUM | AD-24 harness × bridge phase timing | AD-24 | No carrier for per-phase cost; observer cost hides inside excluded `recompute()`; host and op not fixed |
| H19 | MEDIUM | AD-26 single session × proxy HTTP sessions × shared cache | AD-26, AD-37 | Proxy accepts many MCP sessions over one RPC session; AD-26 refusal never fires |
| H20 | LOW | Snapshot parameter override × other readers of the same parameter | AD-5 | Global parameter; `AutoSaver` reads it; restore rule (write-back vs remove) unspecified |

---

## H1 — Unverified objects poison the next recomputing operation · CRITICAL

**Unit A:** author of `recompute: false` on typed tools (AD-5). Commits after the op, no recompute, adds touched names to the unverified set.

**Unit B:** author of `run_mutation` (AD-5 bracket) and `document_undo`. Gate fingerprint → snapshot → transaction → op → `recompute()` → post-verify over this op's `touched` → commit; on failure abort → `recompute()` → prove rollback.

**Both comply.** AD-5: "A later recomputing mutation that fails rolls back only itself and names the failing unverified objects."

**How they diverge.** `document.recompute()` rebuilds every touched object, not only this op's (`usecases/transaction.py:733`). So:

1. **Success path.** `fp_before` holds the stale (pre-edit) shapes of unverified objects. The op's recompute rebuilds them. `changed` now lists objects from the earlier call, attributed to this one. `snapshot_references` was taken before; `audit_references` sees the unverified objects re-pointed → this op's TNP audit is `FLAGGED` for references it never touched.
2. **Failure path.** Abort restores the stale `Shape` values, but the objects stay touched. The mandatory recompute after abort (`transaction.py:780`) rebuilds them with their new parameters. Digest ≠ `fp_before`; mass properties differ (real geometry change) → snapshot restore. FreeCAD persists `Touched="1"` (`src/App/Document.cpp:1441-1442`), so the restored document is touched too, and `_prove_rollback` recomputes it again (`transaction.py:418`) → `RollbackNotProven` → `SPEC_FAILED`, snapshot kept.
3. The snapshot restore closes the document and reopens it from the snapshot file (`transaction.py:345-360`). The reopened document has a **new `Name`** and an **empty undo stack**. AD-5 says "the agent owns undo (`document_undo`) until the checks pass". That undo history no longer exists.
4. `document_undo` also recomputes after undo (`usecases/documents.py:611`). Unverified objects from other calls rebuild, so `matches_pre_op` is false for a correct undo.
5. The same applies to `script_exec` with `recompute: false` and to pending GUI edits by the human: both leave touched objects that the next bracket rebuilds. Neither joins the unverified set under the current text.

**Result.** After one `recompute: false` call that changed geometry, every later failing mutation ends in "rollback not proven", with the document reopened under a new `Name` and no undo history.

**Proposed rule (AD-5, replace the sentence "A later recomputing mutation that fails rolls back only itself and names the failing unverified objects; the agent owns undo (`document_undo`) until the checks pass."):**

> **Pending-recompute closure.** Before its gate fingerprint, every recomputing operation — a typed mutation without `recompute: false`, a batch, `document_undo`, `document_recompute` — closes pending work on its document. Pending work is the unverified set plus every object whose `State` holds `Touched` or `Invalid`. The closure runs `document_recompute` semantics in its own bridge transaction named `buddy: close pending`, commits it, and rolls back nothing. The operation's result reports it in a `pending_closure` block: recomputed names, post-verify verdicts, objects left invalid. The operation takes `fingerprint_before` and `snapshot_references` after the closure. If the closure leaves an object invalid, the operation stops with `RECOMPUTE_ERROR`, `detail.code` `unverified.closure_failed`, names those objects, and does not run its op. A rollback proof therefore never compares against shapes that were stale when hashed. `script_exec` with `recompute: false` adds every object it left touched to the unverified set.

---

## H2 — Queue-limit refusal leaves the posted call alive · CRITICAL

**Unit A:** listener author. Implements the AD-27 queue limit in `Marshal.call`: waits up to the queue limit for the Qt pump to start the body, then returns `TIMEOUT`, `bridge.busy`, `started: false`.

**Unit B:** Qt pump author (`hosts/gui_addon/pump.py`). Runs every posted callable when the main thread is free.

**Both comply.** AD-27 fixes the refusal shape and says "no work started … the caller may send it again". It does not say who owns the queued→started transition, or that a refused call must be withdrawn.

**How they diverge.** `Marshal.call` posts `_run` and then waits (`adapters/marshal.py:79-83`). Nothing withdraws `_run` on timeout. When the main thread frees up (a human recompute ends, a modal dialog closes), the pump runs `_run` and the mutation applies. The caller already got `started: false` and re-sent it. The mutation applies twice. AD-27's own rule "No mutation is ever automatically retried" is defeated by its own `started: false` contract.

A second divergence: Unit C (proxy author) puts the queue limit on the proxy's serialization lock (`hosts/rpc_proxy.py:98-105`). With both A and C, queue time is counted twice from two start points. A call can wait 59 s in the proxy and 59 s in Qt and never hit either limit.

**Proposed rule (AD-27, add after "Only a call that started and passed its run limit is quarantined under this AD."):**

> **One owner of "started".** Per host, the marshal owns the queued→started transition. Each submitted call carries a state cell `queued | started | cancelled`, changed only under one lock. The body moves `queued → started` before it touches FreeCAD, and returns without running when it finds `cancelled`. The waiting side moves `queued → cancelled` at the queue limit. `started: false` may be reported only when that change to `cancelled` succeeded; otherwise the call is running and only the run limit applies. The run limit is counted from `started`, never from submit. Queue time is counted once, from the arrival of the MCP request at the outermost host; that host passes the remaining queue allowance to the listener as `queue_s` in the RPC frame (a frame change under AD-28: `contract_version` bump).

---

## H3 — Read cache answers the AD-27 recovery read · CRITICAL

**Unit A:** proxy cache author (AD-37). Counter read gets no answer because FreeCAD is busy → answer from cache, `stale_possible: true`.

**Unit B:** agent skill / harness following AD-27: after `TIMEOUT`, "recovery is an explicit `query_*` plus fingerprint comparison, never a blind re-call".

**Both comply.** AD-37 allows a cached answer whenever the counter read is unanswered. AD-27's quarantine refuses "further calls" — but a cached read never reaches the listener, so it is not a call the listener refuses.

**How they diverge.** After a run-limit `TIMEOUT` the abandoned op may still hold the GIL. The recovery `query_tree_summary` hits the cache, gets the pre-op tree with `stale_possible: true`, and the agent reads "my feature is not there" → re-sends → double apply when the abandoned op commits. In GUI mode the listener's suspect mark is cleared only by a non-mutating `OK` that reaches it (`adapters/rpc_listener.py:509-516`); a cached `OK` never does, so the agent sees reads succeed while mutations are refused with no explanation.

A related case: the proxy has a mutation for document D in flight (sent, not answered). A parallel read for D (Claude Code runs `readOnlyHint` tools in parallel) gets the pre-mutation cache entry. Its counter cannot have changed yet, so it is not even flagged.

**Proposed rule (AD-37, add):**

> **Cache yields to quarantine and to in-flight writes.** While the session or a document is quarantined or suspect (AD-27), the proxy never answers that document from cache: it forwards, and the refusal or the real answer comes back. Every listener reply and every counter reply carries the quarantined and suspect handles; the proxy drops their cache entries. A cached answer never clears a suspect mark. While the proxy has a mutating call in flight for a document, a cached answer for that document carries `stale_possible: true` whatever the counter says.

---

## H4 — The counter read has no legal channel · CRITICAL (not buildable as written)

**Unit A:** proxy author. Sends the counter read on the existing session connection.

**Unit B:** proxy author. Opens a second authenticated connection for counter reads.

**Both comply** with AD-37 ("the proxy reads the counter with a short budget"). Neither works:

- The listener serves one connection, strictly sequential (`adapters/rpc_listener.py:5-7`, `:366-377`). The proxy holds one lock over every call (`hosts/rpc_proxy.py:98-105`). A's counter read waits behind the in-flight call, so it is "no answer" whenever any call runs — including a long `verify_*` while FreeCAD is idle. The cache then serves stale data for no reason, and forwards nothing until the lock frees.
- B's second connection meets the AD-26 refusal: an authenticated hello while a session is active gets the busy error within 0.2 s (`rpc_listener.py:430-440`).

Also: AD-37 says the listener thread reads the counter "without main-thread marshaling". The serving thread is blocked in `Marshal.call` for the in-flight request. Some other thread must answer, and AD-37 does not name it.

**Proposed rule (AD-37, add; AD-26, amend):**

> **Counter channel.** The listener exposes the counter table on a second channel: a connection authenticated with the session token whose hello names `channel: "counters"`. It accepts only `counter_read` frames; any other method gets `-32601`. Its own listener thread serves it, reads only the pure-Python counter table, and never calls the marshal or FreeCAD. AD-26 counts session connections only; the counter channel is not a second client session. The listener advertises `capabilities.change_counter: true` in the handshake only on a host that runs the document observer.

---

## H5 — Per-call `timeout_s` does not reach the outer timers · HIGH

**Unit A:** `script_exec` author. Validates `timeout_s` against the operator cap (default 600 s) and runs the body with that budget.

**Unit B:** proxy / headless front author. Reuses existing timers.

**Both comply.** AD-4 says the budget is per call; AD-27 says the process that observed the timeout quarantines. Neither says how the per-call budget reaches the other processes.

**How they diverge.**

- GUI: the proxy's `RpcClient` read timeout is fixed at 130 s (`adapters/rpc_client.py:37`). A `script_exec` with `timeout_s: 300` times out in the proxy at 130 s. The client closes the socket (`rpc_client.py:385-387`). The proxy reconnects; the listener is still busy and refuses the hello → `WORKER_CRASHED` busy. The listener itself uses `method.timeout_s` from the registry (`rpc_listener.py:486`), not the per-call value.
- Headless: the front uses `call_budgets()`, one static number per method (`hosts/rpc_proxy.py:79-87`, `hosts/headless/entry.py:115`). It quarantines at the catalog value while the worker is inside its declared budget.
- The batch tool (AD-36) has the same problem: a fixed catalog budget for a variable number of steps.

**Proposed rule (AD-27, add):**

> **One budget per call, set at the edge.** The outermost host that receives the MCP call resolves the run budget once: the catalog budget, the validated `timeout_s` for `script_exec`, or for a batch the sum of its steps' catalog budgets capped by the operator maximum. The budget travels in the RPC frame as `budget_s`. The run-timer owner (listener in GUI mode, front in headless mode) uses `budget_s`. Every outer timer waits `queue_s + budget_s + 5 s`, so it never fires before the run timer of the same call. An outer timer that fires anyway returns `WORKER_CRASHED`, `detail.code` `bridge.unresponsive`, never `TIMEOUT`, and does not quarantine.

---

## H6 — Counter identity: handle, `Name`, restore, GUI close · HIGH

**Unit A:** observer author (`hosts/gui_addon`). Keys counters by FreeCAD document `Name`, the value the App observer slots receive.

**Unit B:** proxy cache author. Keys entries by the bridge `doc` handle, the value in every tool call (AD-20).

**Both comply.** AD-37 says "per-document change counter" and fixes neither key.

**How they diverge.**

- Snapshot restore reopens the document under a new `Name` and rebinds the same handle (`usecases/transaction.py:345-360`, `usecases/documents.py:434-451`). A `Name`-keyed counter starts again for the new `Name`; the handle → `Name` link is lost.
- The human closes `Unnamed` and creates a new `Unnamed`. The counter starts at the same value; the proxy's entry for the old handle can match by value.
- The listener thread cannot map a handle to a `Name`: the registry holds `App.Document` objects (`documents.py:385-390`), and reading `.Name` off-thread is a FreeCAD call (AD-2). A GUI-closed document leaves a dead object (`documents.py:407-420`).
- `document_list` lists every FreeCAD document, including ones the human opened, minting handles for them (`documents.py:735-738`). No per-document counter changes when the human opens a file, so a cached `document_list` misses it.
- The current fingerprint cache is keyed by `doc.Name` (`usecases/fingerprint.py:415`); it is protected by `isEqual`, but the AD-6 link rule (H13) has no such guard.

**Proposed rule (AD-37, add):**

> **Counter identity.** The counter table is keyed by bridge handle, never by FreeCAD `Name`. Each entry is `(epoch, counter)`. `epoch` is a random token minted when the handle is bound or rebound (`document_open`, `document_create`, snapshot-restore rebind) and when the observer sees the bound document deleted. Only the main thread writes the table (observer slots, registry bind, rebind and release); other threads read it without locks. A cache entry is used only on equal `(handle, epoch, counter)`. An unknown handle makes the proxy forward, never answer from cache. A session-level `(epoch, counter)`, bumped on document created, opened, closed or relabelled, keys `document_list`.

---

## H7 — Cache fill race; cached envelope keeps stale rendering and framing · HIGH

**Unit A:** proxy author. On a changed counter, forwards the read, gets result R, then reads the counter again (value C2) and stores R under C2.

**Unit B:** the FreeCAD side, which renders results per call: floats rounded to `Decimals` read on every call, `RoundToDisplay` read per call (Consistency Conventions, Numbers), and a `framing` block with `checked: "computed"` attached by `with_framing` (AD-32).

**Both comply.** AD-37 says "changed → forward and refresh"; it does not say which counter value the refreshed entry carries, nor which parts of an envelope may be replayed.

**How they diverge.**

- A change that lands between R and C2 is stored as fresh under C2. The entry stays stale until the next unrelated change.
- The human changes `Decimals` from 2 to 4. Nothing in the document changes. Cached answers keep 2 decimals.
- A cached envelope replays `framing: {checked: "computed"}`. AD-32: "Claiming freshness the bridge cannot prove is the failure this prevents."
- Bridge-owned state shown in results (unverified set, AD-5; frozen list, AD-38) changes without a FreeCAD property change. Example: `document_recompute` clears the set without changing a shape. The counter does not move; cached answers show the old set. `Std_ToggleFreeze` changes only status bits and `ReadOnly` flags (`src/App/DocumentObject.cpp:224-244`), which fire `signalTouchedObject`, not a property change.

**Proposed rule (AD-37, add):**

> **Cache fill and replay.** A forwarded read returns the counter value it ran under. The value is sampled on the main thread inside the same marshaled call, before the read. The proxy stores the entry under that value only. The counter reply also carries the rendering inputs — `Decimals`, `RoundToDisplay`, unit schema — and they are part of the cache key. A change to bridge-owned per-document state that results report (unverified set, frozen list, suspect mark) bumps the document's counter. A cached envelope never carries a `framing` block or the framing line: the proxy removes both.

---

## H8 — Cache lands in the headless host · HIGH

**Unit A:** proxy cache author. Puts the cache in `build_proxy_registry`, the natural place for "the proxy".

**Unit B:** headless front author. Already builds its registry with `build_proxy_registry` (`hosts/headless/entry.py:189`).

**Both comply.** AD-37 binds `hosts/gui_external`; the shared registry lives in `hosts/rpc_proxy.py`.

**How they diverge.** The headless worker runs no GUI addon, so no observer exists. A counter read gets no answer → "FreeCAD is busy" → every read after the first is served from cache with `stale_possible: true`. Or the implementer maps "no counter" to "unchanged" and serves stale data with no flag.

**Proposed rule (AD-37, add):**

> **Cache only where a counter exists.** The proxy enables the cache only when the listener handshake advertises `change_counter`. Without it, every read is forwarded. The headless worker never advertises it.

---

## H9 — `feature_freeze` through `Std_ToggleFreeze` · HIGH

**Unit A:** freeze tool author. Drives `Std_ToggleFreeze` as AD-38 says.

**Unit B:** AD-5 / AD-20 / AD-33 owners: undo history is bridge-owned; an explicit handle, never an implicit GUI target; no unrequested GUI change.

**Both comply** with their own AD.

**How they diverge.** `StdCmdToggleFreeze::activated` (`src/Gui/CommandFeat.cpp:203-224`):

- acts on `Gui::Selection().getCompleteSelection()` — the tool must replace the human's selection;
- **toggles** — `feature_freeze` on an object that is already frozen unfreezes it;
- calls `Command::openCommand("Toggle freeze")` and `commitCommand()` — its own transaction. Inside a bridge transaction this commits the bridge's transaction first (AD-5's own note: "FreeCAD commits the active transaction when a new one opens"). Outside one, it is a mutation outside a bridge transaction.

AD-38 also says `feature_unfreeze` "triggers one rebuild" but does not say whether that rebuild is an AD-5 bracket. `unfreeze()` only calls `touch()` (`DocumentObject.cpp:246-261`); the rebuild is a recompute that changes geometry.

**Proposed rule (AD-38, replace "`feature_freeze` and `feature_unfreeze` drive FreeCAD's own `Std_ToggleFreeze` on the named objects."):**

> `feature_freeze` and `feature_unfreeze` set a target state; they never toggle. An object already in the target state is reported `unchanged` and left alone. The tool saves the human's selection, selects exactly the named objects of the named document that need the change, runs `Std_ToggleFreeze`, and restores the saved selection in a `finally`. It runs with no bridge transaction open, so the command's `Toggle freeze` entry is its own undo entry. `feature_unfreeze` then adds the unfrozen objects to the unverified set; the rebuild is a `document_recompute` (or the next recomputing mutation's closure, H1), never a recompute outside the AD-5 rules.

---

## H10 — Freeze state is invisible to rollback proof and undo · HIGH

**Unit A:** batch author (AD-36). The exclusion list names `script_exec`, `preview_dry_run`, `document_*` lifecycle tools and the batch tool. `feature_freeze` is a typed mutating tool, so it is a legal step.

**Unit B:** `run_mutation` rollback proof (AD-5). Digest equality, else mass-property invariants.

**Both comply.**

**How they diverge.** Freeze is `ObjectStatus::Freeze` plus property `ReadOnly` flags (`DocumentObject.cpp:224-244`). Neither is a property value, so `abortTransaction` and `undo()` do not restore them.

- Batch: step 1 `feature_freeze X`, step 3 fails → abort. Freeze changes no shape → digest equal → `rolled_back_verified`. X stays frozen. The proof reports a full rollback that did not happen.
- Batch: step 1 `feature_unfreeze X`, step 3 fails → abort → recompute rebuilds X (no longer frozen) against changed upstream → proof fails → snapshot restore (H1 consequences).
- `document_undo` on the `Toggle freeze` entry: no property changed, fingerprint unchanged → `matches_pre_op: true` while X keeps its new freeze state.

**Proposed rule (AD-36 exclusion list, add `feature_freeze` and `feature_unfreeze`; AD-5, add):**

> The frozen set of a document is part of every rollback proof. `run_mutation` records it before the op and compares it after the rollback; a difference fails the proof. `document_undo` refuses an undo entry created by `Std_ToggleFreeze` (`INVALID_INPUT`, `detail.code` `undo.freeze_toggle`) and names the inverse tool.

---

## H11 — Stale shapes have two vocabularies (frozen vs unverified) · HIGH

**Unit A:** `document_recompute` author (AD-5): "recompute plus the full post-verify over the unverified set … clear the objects that pass."

**Unit B:** freeze author (AD-38): a frozen object is never recomputed (`DocumentObject::mustRecompute` returns false, `DocumentObject.cpp:279-283`).

**Both comply.**

**How they diverge.**

- An object joins the unverified set, then gets frozen (by the agent or the human). `document_recompute` skips it. Its stale shape is valid, so post-verify passes and the object is cleared. It was never rebuilt with its new parameters.
- AD-38 makes `verify_*` and `export_*` warn when a frozen object is in scope. AD-5 gives no such rule for unverified objects. `export_step` of an unverified object exports its stale shape; the AD-9 round trip of that stale shape passes; the result is `OK`. The only signal is the unverified-set field, which AD-5 says is "reported in every result" but not as a warning.

**Proposed rule (AD-5, add):**

> `document_recompute` never clears a frozen object from the unverified set; it lists it under `frozen_unverified`. `verify_*` and `export_*` raise the same warning for an unverified object in scope as AD-38 raises for a frozen one, with the cause named (`unverified` or `frozen`). One helper in `usecases/documents` returns both lists for a scope; no tool computes either on its own.

---

## H12 — Unverified set has no key and no lifecycle · HIGH

**Unit A:** `documents` use case (owner, AD-5). Holds the set in memory.

**Unit B:** AD-20 lifecycle and AD-5 restore: close, reopen, snapshot-restore rebind, human `Ctrl+Z`, `document_undo`.

**Both comply.** AD-5 names the owner but not the key, the seed, or the events that change the set.

**How they diverge.**

- Keyed by `App.Document` object or `Name`: a snapshot restore (new object, new `Name`) drops the set silently. Keyed by handle: it survives.
- Save, close, reopen: FreeCAD keeps `Touched="1"` in the file (`Document.cpp:1441-1442`); the in-memory set is empty. The reopened document reports "nothing unverified" for objects that were never rebuilt.
- `document_undo` of a `recompute: false` call: one implementer removes the reverted names, another keeps them. Removal is wrong when an earlier call also touched those objects.
- Human `Ctrl+Z` or a GUI edit: the bridge sees nothing.

**Proposed rule (AD-5, add):**

> The unverified set is keyed by bridge handle and moves with it on rebind. `document_open` seeds it with every object whose `State` holds `Touched` or `Invalid`. `document_close` drops it. `document_undo` never removes a name; only a post-verify that passes removes a name. Results report the set as names plus a `source` per name (`recompute_false`, `script_exec`, `opened_touched`, `unfrozen`).

---

## H13 — AD-6 link entry reuse: pass order and key · HIGH

**Unit A:** fingerprint cache author. Reuses a link entry "while its linked object's entry and its own placement and scale are unchanged".

**Unit B:** existing pass structure: one loop over `sorted(doc.Objects, key=Name)` (`usecases/fingerprint.py:416`).

**Both comply.**

**How they diverge.**

- `Link` sorts before `Pad`. When the link is processed, `Pad`'s current entry does not exist yet. A compares against `Pad`'s previous-pass entry, finds it unchanged, and reuses a stale link entry, although `Pad` changed in this pass. The digest is wrong. `changed` misses the link. The rollback proof uses `fresh=True`, so it sees a difference from the stale gate fingerprint → false "rollback not proven" → snapshot restore.
- "Placement and scale" omit inputs that change the link's shape: `LinkTransform`, `ScaleVector` vs `Scale`, link arrays (`ElementCount`, `PlacementList`, `ScaleList`, `VisibilityList`), a sub-element target (`LinkedObject` with subnames), `LinkCopyOnChange`, and a target in another document, whose entry is in another document's cache or nowhere.

**Proposed rule (AD-6, replace the `App::Link` sentence):**

> An `App::Link` entry is reused only when its linked object's entry **from the same pass** is unchanged and every link input is unchanged: `LinkedObject` with subnames, `LinkPlacement`, `Placement`, `Scale`, `ScaleVector`, `LinkTransform`, `LinkCopyOnChange`, and for a link array `ElementCount`, `PlacementList`, `ScaleList` and `VisibilityList`. Link entries are resolved after every non-link entry of the pass, in dependency order. A link whose target is in another document, or not yet resolved in this pass, is computed fresh. Digest order stays by `Name`.

---

## H14 — Batch step contract is open · HIGH

**Unit A:** batch author who reuses the typed tool wrappers per step and passes `recompute: false` to each ("steps skip their own `recompute()`").

**Unit B:** batch author who calls each step's op body inside one bracket.

**Both comply.** AD-36: each step names a typed tool "with exactly that tool's input schema"; "steps skip their own `recompute()`".

**How they diverge.**

- A's wrappers each commit (AD-5: `recompute: false` "commits after the op") and add names to the unverified set. The batch becomes N transactions, not one. B is one transaction.
- "Exactly that tool's input schema" includes `doc`, `confirm`, `preview_id` and `recompute`. Steps can name two documents (two transactions; AD-20 single writer per document). Each step can carry its own `confirm` token; AD-10 does not say whether the gate runs per step or per batch.
- The bracket reads `refs_written` once, after the op and before recompute (`transaction.py:730-732`). With intermediate recomputes (AD-36), the references written by step 1 are gone by the end. The audit cannot tell what step 1 wrote from what FreeCAD re-pointed, so it flags or excuses the wrong references.
- The batch budget is a fixed catalog value for a variable number of steps (H5).

**Proposed rule (AD-36, add):**

> A batch carries one `doc` and at most one `confirm`/`preview_id`; the AD-10 gate runs once, for the whole batch. Step `params` follow the step tool's schema minus `doc`, `confirm`, `preview_id` and `recompute`; a step that carries any of them is `INVALID_INPUT` naming the step index. The batch runs each step's op body inside its one bracket and never calls a tool wrapper. Before any intermediate recompute, the batch reads `refs_written` for the steps since the last read and merges them; the TNP audit uses the merged reading. The batch budget follows H5.

---

## H15 — Two frozen detectors already exist · MEDIUM

**Unit A:** shim author. Implements the AD-38 probe: frozen when every property is `ReadOnly`.

**Unit B:** AD-7 Layer 0 and `_invalid_objects`. They read `getStatusString()` (`usecases/tnp_guard.py:579`, `usecases/transaction.py:205`, `usecases/preview.py:208`).

**Both comply.**

**How they diverge.** AD-38 says "FreeCAD 26.3 exposes no freeze flag to Python". But `getStatusString()` is bound to Python and returns `"Freezed"` for a frozen object that is not in error (`src/App/DocumentObject.cpp:315-316`; binding at `DocumentObjectPyImp.cpp:509-516`). `State` shows `Up-to-date` for a frozen object (`DocumentObjectPyImp.cpp:216-250`). So there are already two detectors with different answers:

- Probe false negative: `freeze()` sets `ReadOnly` only on the properties that exist at that moment (`DocumentObject.cpp:228-238`). A dynamic property added later is not `ReadOnly`.
- Probe false positive: a `script_exec` that sets every property `ReadOnly` with `setEditorMode`.
- `getStatusString()` hides freeze when the object is in error.

AD-38 also scopes the tools to the GUI host. A file saved with `Freeze="1"` reloads frozen on any host (`Document.cpp:1687-1690`). An implementer who gates the whole freeze feature on the GUI host skips the warnings in headless.

**Proposed rule (AD-38, replace "FreeCAD 26.3 exposes no freeze flag to Python, so one shim probe detects it: an object is frozen when every property is `ReadOnly`, which `DocumentObject::freeze()` sets."):**

> One shim function, `is_frozen(obj)`, is the only detector. It returns true when `obj.getStatusString() == "Freezed"`. When the object is in error, which hides that string, it falls back to the `ReadOnly` probe over the object's static properties. Layer 0 and `_invalid_objects` treat `"Freezed"` as not an error and report the object through the frozen list. Detection and warnings run on every host; only the two toggle tools are GUI-only.

---

## H16 — Progress and quarantine have two meanings · MEDIUM

**Unit A:** proxy author. Sends `notifications/progress` "queued" while waiting for the proxy lock, "running" after it sent the frame.

**Unit B:** listener author. The call can still sit in the Qt queue after the frame arrives.

**Both comply.** AD-27 puts progress in the proxy and gives it no way to learn the listener's state. The listener writes one reply frame per request and no interim frames (`rpc_listener.py:366-377`).

**How they diverge.** The proxy reports "running" for a call that waits behind a human recompute. The caller's decision to wait or give up uses the wrong state.

**Second pair.** AD-27 says on timeout "further calls are refused with `TIMEOUT`". The GUI listener marks only the document suspect and refuses only mutating calls on it, with `INVALID_INPUT` (`rpc_listener.py:466-470`). The headless front refuses every call (`hosts/headless/entry.py:62-84`). With the new queue limit, a GUI call that arrives during an abandoned op waits in the Qt queue and gets `bridge.busy` / `started: false` ("send it again"). The headless host returns a quarantine refusal for the same situation. AD-27 also does not say which wins when both apply.

**Proposed rule (AD-27, add):**

> The listener answers a `call_state` frame on the counter channel (H4) with `queued | running | none` and elapsed seconds for the current call; the proxy's progress notifications report that answer. Quarantine is checked before queueing. A call refused because of quarantine gets `TIMEOUT`, `detail.code` `bridge.quarantined`, `data.started: false`, and `data.retry: "after_recovery"`; `bridge.busy` is used only when no quarantine applies. GUI and headless hosts apply the same quarantine scope: every call against the quarantined document, and every mutating call in the session.

---

## H17 — UAT runs on an unsupported FreeCAD · HIGH

**Unit A:** AD-11 owner. FreeCAD 26.3.x only, "blocking CI and the UAT container". Fixtures re-saved on 26.3. "A file saved by 26.3 may not load in 1.1."

**Unit B:** UAT container. `ARG FREECAD_APPIMAGE=FreeCAD_1.1.4-Linux-x86_64-py311.AppImage` (`tests/close-loop/docker/Dockerfile:63`). `CLAUDE.md` section 9 also says "drives FreeCAD 1.1.4".

**Both comply** with the document each reads.

**How they diverge.** UAT gates run on a build AD-11 calls unsupported, without fine-grained recompute, which AD-11 "relies on" and AD-24's overhead budget assumes. Fixtures re-saved on 26.3 under AD-11 may not load there. Source-verify claims are read from `docs/references/FreeCAD` at `weekly-2026.12.09`, the canary line, not the 26.3 tag (AD-30 line 290 still cites 1.1).

**Proposed rule (AD-11, add):**

> The UAT container pins the same FreeCAD 26.3.x patch as the blocking CI leg; one change bumps both. A source-verify claim cites the `docs/references/FreeCAD` checkout at the 26.3.x release tag. A claim read from the development-line checkout is canary evidence only.

---

## H18 — AD-24 overhead budget has no carrier · MEDIUM

**Unit A:** harness author. Measures wall-clock per call and subtracts a recompute time.

**Unit B:** bridge author. Owns the only clock that sees the phases inside the bracket.

**Both comply.** AD-24 says the harness measures "gate fingerprint, snapshot, fingerprint after and post-verify, excluding FreeCAD's `recompute()`", on "one fixed reference document". It names no carrier for phase times, no host, and no reference op.

**How they diverge.** The harness cannot split a call into phases from outside. If the bridge reports phase times, no contracts field exists (AD-28). The AD-37 observer runs a Python slot on every property change during `recompute()`; that cost falls inside the excluded recompute and never fails the budget. A `recompute: false` call has no post-verify, and a batch has one bracket for N steps, so "per mutation" gives three numbers. GUI and headless hosts give different numbers.

**Proposed rule (AD-24, add):**

> The bracket reports its phase times in a contracts-defined `timings` block (additive under AD-28): `gate_fingerprint`, `snapshot`, `recompute`, `post_verify`, `fingerprint_after`, `closure` (H1), monotonic seconds. The harness grades the budget from that block on a fixed reference op list (one typed mutation, one `recompute: false` mutation, one five-step batch) on the headless host in the UAT container image. Observer slot time is measured separately and counted as bridge overhead.

---

## H19 — AD-26 single session is not enforced where clients connect · MEDIUM

**Unit A:** listener author. Refuses a second RPC client (`rpc_listener.py:430-440`).

**Unit B:** proxy author. Serves MCP over `StreamableHTTPSessionManager` (`hosts/gui_external/entry.py:110`), which accepts many MCP sessions, all over the proxy's one RPC session.

**Both comply.** AD-26 binds "RPC listener, MCP server", and the listener is where the refusal is built.

**How they diverge.** Two MCP clients with the bearer token both reach the document through one RPC session; the AD-26 refusal never fires, and the preview → apply fingerprint precondition that multi-client mode requires is never switched on. The AD-37 cache is shared between them. One client's in-flight mutation is the other client's stale cache (H3).

**Proposed rule (AD-26, add):**

> The MCP proxy enforces the single session at the MCP layer: a second MCP session while one is active is refused with the AD-26 busy detail, unless the operator enabled multi-client mode. In multi-client mode the read cache is partitioned per MCP session for the in-flight rule of H3.

---

## H20 — Snapshot parameter override is a global write · LOW

**Unit A:** snapshot author. Sets `SaveBinaryBrep=true` and a low `CompressionLevel` in `BaseApp/Preferences/Document`, calls `saveCopy`, restores.

**Unit B:** other readers of the same parameters: `Document::saveToFile` (`src/App/Document.cpp:1971`, `:2041`) and the recovery `AutoSaver` (`src/Gui/AutoSaver.cpp:183`).

**Both comply.** AD-5 says "set only around the `saveCopy` call and restored after it".

**How they diverge.** The override is visible to every reader while it is set. Any code that processes Qt events during the window (a progress bar's `processEvents`, `src/Gui/ProgressBar.cpp:188`) can run an `AutoSaver` save under the override. "Restored" has two readings: write back the old value (which creates an explicit key where the operator had none and pins the current default) or remove the key when it was absent. An exception in `saveCopy` without a `finally` leaves the override in place until FreeCAD exits, and FreeCAD then writes it to `user.cfg`.

**Proposed rule (AD-5, add after the snapshot sentence):**

> The override is applied and restored in one `try`/`finally` around `saveCopy` alone. Restore removes a key that was absent before and writes back a key that was present. If the restore fails, the bridge refuses further mutations with `INVALID_INPUT`, `detail.code` `snapshot.params_unrestored`, until the operator restarts FreeCAD.

---

## Not holes (checked, rejected)

- **AD-4 `timeout_s` cap vs AD-27 quarantine for `script_exec`.** AD-5 and AD-27 agree that a late `script_exec` return commits and nothing aborts it. Consistent.
- **AD-6 `isEqual` reuse across documents with a reused `Name`.** The fingerprint cache is keyed by `doc.Name`, but `isEqual` compares the `TShape`, so a new document never reuses an old entry. Safe for plain shapes; the link rule (H13) has no such guard.
- **AD-37 counter read during a recompute.** The recompute holds the GIL, so no listener thread runs and the read gets no answer. AD-37 already treats that as "busy". Consistent once H4 gives the read a channel.
