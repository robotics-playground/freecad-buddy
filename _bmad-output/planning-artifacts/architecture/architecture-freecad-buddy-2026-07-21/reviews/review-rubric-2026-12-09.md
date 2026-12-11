---
review: rubric
target: ARCHITECTURE-SPINE.md (update 2026-12-09)
scope: AD-4, AD-5, AD-6, AD-11, AD-13 (touched), AD-24, AD-27 amendments; new AD-36, AD-37, AD-38; Capability map row; Deferred rows
input: research/technical-freecad-gui-freeze-mcp-performance-research-2026-12-09.md; .memlog.md entries dated 2026-12-09
date: 2026-12-09
verdict: NOT READY. 1 critical, 6 high. Fix before design docs and stories are cut.
---

# Rubric review — spine update 2026-12-09

## Verdict

Not ready. The update records every memlog decision, but several rules cannot be built as
written, or two careful implementers will build them in different ways:

- The new `recompute: false` path breaks the AD-5 rollback proof of the next mutation (critical).
- AD-37 needs an RPC channel that today's listener and AD-26 do not allow.
- AD-38 drives a GUI toggle command that opens its own transaction and acts on the whole
  selection. Its stated premise ("no freeze flag in Python") is wrong.
- AD-27 does not say which process owns the queue limit. The one process that can own it is not named.

Method: each changed or new AD was read against the checklist in the brief. Claims were checked
against `src/freecad_buddy` and `docs/references/FreeCAD` (main `4fc66f7`, 2026-12-08).

## Severity counts

| Severity | Count |
|----------|-------|
| critical | 1 |
| high | 6 |
| medium | 5 |
| low | 5 |

## Findings

### F1 — critical — AD-5: `recompute: false` chain breaks the next mutation's rollback proof

**Quote (AD-5):** "A typed mutation called with `recompute: false` commits after the op with no
`recompute()` and no post-verify; the objects it touched join the document's **unverified set** …
A later recomputing mutation that fails rolls back only itself and names the failing unverified
objects".

**Problem.** The next recomputing mutation M takes its gate fingerprint over the **stale** shapes
of the unverified objects. Code: `usecases/transaction.py:707` `fp_before = fingerprint(document)`.
If M fails, AD-5 runs `abortTransaction → recompute()`. That recompute also rebuilds the unverified
objects, because their property edits were committed earlier and the abort does not revert them.
The proof then compares a fresh record to `fp_before` (`transaction.py:410`
`record = fingerprint(document, fresh=True)`). The unverified objects now have new shapes, so both
the digest and the mass-property invariants differ. The bracket then falls to snapshot restore
(`transaction.py:417-419`: `_restore_from_snapshot`, `restored.recompute()`, fresh fingerprint).
That restore recomputes again, gets the same mismatch, and raises `RollbackNotProven`. Result:
- Every failure after a chain is reported as an unproven rollback, not "rolls back only itself".
- The live document is swapped for a reopened snapshot. The GUI undo stack is lost.

Implementers will diverge here. One recomputes before the gate fingerprint, which is a mutation
outside a bridge transaction (AD-5 bans it). One leaves the unverified objects out of the
comparison. One skips the post-abort recompute.

**Proposed fix.** Add one rule to AD-5: *a recomputing mutation on a document whose unverified
set is not empty first runs the `document_recompute` closer as its own bridge transaction (own
undo entry, own audit record). If that closer reports failing unverified objects, the mutation
does not start (`RECOMPUTE_ERROR`, `detail.code` `mutation.unverified_failed`, failing objects
named). If it passes, the gate fingerprint is taken after it.* This keeps the user's choice "A"
(the agent owns undo, nothing is rolled back for it). It also makes the gate fingerprint a
recomputed state again, so the AD-5 proof stays sound.

### F2 — high — AD-37: the counter probe has no channel; the counter has no identity

**Quote (AD-37):** "read by the listener thread without main-thread marshaling … The proxy reads
the counter with a short budget (about 0.2 s)".

**Problem 1 — no channel.** The listener serves one connection, strictly in sequence. Its one
serving thread blocks in `marshal.call` for the whole call:
- `adapters/rpc_listener.py:7`: "Requests run strictly sequentially per connection".
- `rpc_listener.py:488`: `env = self._marshal.call(...)`.

A second authenticated connection is refused as a second client (AD-26; `rpc_listener.py:443-446`
`RPC_BUSY_MESSAGE`). The proxy also holds one lock around the shared client (`hosts/rpc_proxy.py`
`with lock: return client.call(name, params)`). So while any call is in flight, which is the case
the cache exists for, no probe can reach the listener. Three implementers can build three things:
- a second probe connection, which breaks AD-26 as implemented;
- frame multiplexing on one connection, which changes the RPC wire, so AD-28 requires a
  `contract_version` bump;
- "lock held → busy → `stale_possible`" with no probe at all.

**Problem 2 — counter identity.** The rule gives a per-document counter but no epoch. Close and
reopen a document with the same `Name` and its counter starts at 0 again. A cache entry recorded
at counter 0 before the close is then a false hit. This holds even when the file changed on disk
in between. `document_list` changes on open, close and rename, which no per-document counter sees.

**Proposed fix.** In AD-37, fix the channel: either (a) the listener gets a dedicated read-only
probe method served by the accept thread outside the session queue, with an AD-26 carve-out
written into AD-26 and a `contract_version` bump under AD-28; or (b) say there is no probe while
a call is in flight: the proxy answers from cache with `stale_possible: true` whenever its own
RPC lock is held. Option (b) is simpler and gives the same result during a GIL hold. Key freshness
on `(session_id, doc Name, open_epoch, counter)`. Add one application-level counter for
`document_list`.

### F3 — high — AD-38: `Std_ToggleFreeze` toggles the whole selection inside its own transaction; the detector premise is wrong

**Quote (AD-38):** "`feature_freeze` and `feature_unfreeze` drive FreeCAD's own `Std_ToggleFreeze`
on the named objects … FreeCAD 26.3 exposes no freeze flag to Python, so one shim probe detects it:
an object is frozen when every property is `ReadOnly`".

**Problem 1 — the command.** `src/Gui/CommandFeat.cpp:202-222`:
```
std::vector<Gui::SelectionSingleton::SelObj> sels = Gui::Selection().getCompleteSelection();
Command::openCommand(QT_TRANSLATE_NOOP("Command", "Toggle freeze"));
... if (obj->isFreezed()) obj->unfreeze(); else obj->freeze();
Command::commitCommand();
```
- It **toggles**. `feature_freeze` on an object that is already frozen unfreezes it. The rule does
  not say whether to filter first or refuse.
- It acts on the **complete selection across all documents**. The bridge must replace the human's
  selection, which is human-owned GUI state in the spirit of AD-33. If the selection is not
  cleared first, objects in other documents get toggled too.
- It opens its own GUI transaction. Inside an AD-5 bracket this commits the bridge transaction
  early and splits the undo history; AD-5 states this effect for `script_exec`. Outside a bracket
  it is a mutation outside a bridge transaction, which AD-5 bans ("Undo history is bridge-owned").
  The spine does not say whether freeze is an AD-5 mutation, a view-only op like
  `view_fit_viewport`, confirm-gated (AD-10), a batch step (AD-36), or audited (AD-17).
- `unfreeze()` only calls `touch()` (`DocumentObject.cpp:246-258`). It recomputes nothing.
  "`feature_unfreeze` triggers one rebuild" does not say who recomputes: the tool, under AD-5 with
  post-verify and a run budget fit for the measured 27 s fuse, or the next mutation.

**Problem 2 — the detector.** Python can read the flag. `DocumentObject::getStatusString()` returns
`"Freezed"` for a frozen object that is not in error (`src/App/DocumentObject.cpp:315-316`). It is
bound to Python (`src/App/DocumentObjectPyImp.cpp:509`). `post_verify` already calls it
(`usecases/transaction.py` docstring of `post_verify`, step 1). The "every property ReadOnly" probe
is weaker. `freeze()` records properties that were read-only already (`DocumentObject.cpp:229-236`).
So an object whose properties are all read-only by design reads as frozen (false positive). An
object with no editable property is ambiguous. This is the "two different frozen-object detectors"
outcome AD-38 is meant to prevent: one implementer finds `getStatusString`, another follows the spine.

**Proposed fix.** Rewrite the AD-38 rule:
- The shim detects freeze with `getStatusString() == "Freezed"`, capability-probed on 26.3. The
  ReadOnly scan is a fallback only when the probe fails. Verify on the 26.3 tag; this review read
  main `4fc66f7` only.
- `feature_freeze`/`feature_unfreeze` are idempotent: skip objects already in the target state.
- The tool saves the selection, sets it to exactly the named objects of the named document, runs
  the command, and restores the selection in `finally`.
- Decide the transaction model. Recommended: run outside the AD-5 bracket as an audited op with
  its own single undo entry, as AD-31 does for `view_fit_viewport`, and record that exception in AD-5.
- `feature_unfreeze` takes `recompute` like other typed tools. Its default recompute runs under
  AD-5 with the full post-verify.
- Freeze tools are never AD-36 steps.

### F4 — high — AD-27: queue owner not fixed; `started: false` is provable in one process only; deadlines not propagated

**Quote (AD-27):** "A call still waiting in the queue at its queue limit … is refused with
`TIMEOUT`, `detail.code` `bridge.busy` and `data.started: false`" · Binds (memlog): "listener,
marshal, proxy".

**Problem.**
1. Today there is one real queue: the proxy's client lock (`hosts/rpc_proxy.py`, "A single lock
   serializes the shared client"). The listener connection is sequential, so at most one call sits
   in the Qt queue. An implementer who puts the queue-limit check in the listener or the marshal
   hits two problems:
   - The check cannot run while FreeCAD holds the GIL. AD-2 says no thread inside FreeCAD can
     time out a C++ call.
   - The check cannot prove "not started": the call may be dequeued while the refusal is being
     written.

   An implementer who puts the check in the proxy can prove it: the frame was never written. The
   spine does not choose, so `bridge.busy` will mean different things in different hosts.
2. `script_exec` `timeout_s` goes up to 600 s (AD-4), but the proxy read timeout defaults to 130 s
   (`adapters/rpc_client.py:37` `_DEFAULT_READ_TIMEOUT_S = 130.0`). The proxy then reports its own
   `TIMEOUT` at 130 s (`rpc_client.py:385-387` "listener read timed out") while the listener still
   runs the script. Two processes observe two different timeouts. AD-27 needs one observer.
3. The headless front uses the same proxy registry (`hosts/rpc_proxy.py` module docstring). The
   rule names "the MCP proxy" only. It is not clear whether the headless front sends progress
   notifications and enforces the queue limit.
4. The progress phases "queued" and "running" need a signal that the call started. The proxy can
   use "frame written". A listener-side "dequeued" signal is a new RPC frame (AD-28 bump).

**Proposed fix.** In AD-27:
- The queue is the wait for the single RPC connection, inside the process that owns the
  `RpcClient`: the GUI proxy, or the headless front.
- A call has started when its request frame is written. Only that process decides
  `bridge.busy`/`started: false`, and it reports "queued" before the write and "running" after.
- The run limit is enforced by the listener's marshal (GUI) or the front (headless), as before.
  The `RpcClient` read timeout for a call is `run limit + margin`, computed from the call's own
  `timeout_s` when one is given, never from the 130 s default.
- The headless front follows the same rule.

### F5 — high — AD-5 × AD-9 / AD-13 / AD-36: unverified geometry is invisible to verify, export and gates; the single-tool path reads stale geometry

**Quote (AD-5):** "reported in every result" · **(AD-38):** "`verify_*` and `export_*` add a warning
when a frozen object is in scope, because its shape can be out of date."

**Problem.**
- AD-38 warns about stale frozen shapes. The same stale-shape case for the unverified set gets no
  rule. `export_step` on a document with pending `recompute: false` edits writes old geometry. Its
  verify leg re-imports that same old geometry and returns `OK`. That is the "well-formatted report
  over a bad part" AD-17 prevents, and AD-9's `OK` loses its meaning. A gate (AD-13) can grade a
  part with unverified edits.
- AD-36 recomputes before a step that reads geometry an earlier step produced. A single typed call
  with `recompute: false` gets no such rule. A `feature_fillet` with edge selectors, a
  `sketch_create` on a face, or a TNP-resolved selector on an unverified object resolves against
  stale geometry.

**Proposed fix.** Add to AD-5:
- `export_*` refuses (`INVALID_INPUT`, `detail.code` `document.unverified`) when its scope meets
  the unverified set.
- `verify_*` adds the same warning AD-38 uses.
- The gate runner refuses to grade a document with a non-empty set.
- A `recompute: false` call whose op reads geometry of an unverified object (the same per-tool
  "reads geometry" flag as AD-36) is refused, or recomputes first by the F1 rule.

### F6 — high — AD-36: "exactly that tool's input schema" lets steps carry `doc`, `confirm`, `recompute`; created names are not guaranteed

**Quote (AD-36):** "each `{tool, params}` naming a typed mutating tool with exactly that tool's
input schema. The whole batch is **one AD-5 mutation**".

**Problem.** Typed tool schemas carry `doc`, `confirm`, and now `recompute`. Code:
`usecases/sketches.py:626-633` `sketch_create(…, doc, name, plane, face, body, confirm, …)`.
- A step with a different `doc` cannot share one per-document transaction (AD-5, AD-20).
- Per-step `confirm` tokens conflict with one gate (AD-10).
- A per-step `recompute` has no meaning beside the batch's own recompute rule.
- A step names objects that an earlier step created by the requested `name`. FreeCAD silently
  suffixes a name that collides (`Sketch` → `Sketch001`), so later steps address the wrong object
  or a missing one. Implementers will build different reference schemes, for example `$0.name`
  placeholders or label lookup.

Also undecided: the batch run limit (AD-27 says typed tools keep catalog-fixed budgets, and a
batch has none), and whether the audit log holds one record or one per step (AD-17).

**Proposed fix.** In AD-36:
- Steps omit `doc`, `confirm` and `recompute`. The batch carries one `doc`, one `confirm` (AD-10)
  and its own recompute rule. A step that sends any of these is `INVALID_INPUT` before the
  transaction opens.
- All step params are validated before the gate.
- A requested `name` must be created exactly as requested, or the step fails.
- The batch writes one audit record that lists step tool names and params digests.
- The run limit is a catalog value for the batch tool, or the sum of the step budgets. Pick one.

### F7 — high — AD-6: the link cache key misses shape inputs; the spine does not keep rollback proofs off the cache

**Quote (AD-6):** "reuses an `App::Link` entry while its linked object's entry and its own
placement and scale are unchanged".

**Problem.**
- An `App::Link` shape depends on more than placement and scale. Other inputs: `LinkTransform`,
  non-uniform `ScaleVector`, link arrays (`ElementCount`, per-element placements, `PlacementList`),
  sub-element links (`LinkedObject` with subnames), link-to-link chains, and links to an object in
  another document, which has no entry in this document's cache.
- A stale reused entry has two effects:
  1. `fp_before` (cached, `transaction.py:707`) differs from the fresh proof record
     (`transaction.py:410`). This triggers a needless snapshot restore, which swaps the document.
  2. `document_undo` compares **cached** fingerprints (`usecases/documents.py:670,678`) against
     `expect_fingerprint`. If the undo changed an array count and the cache key did not see it,
     the undo proof is a false pass.
- Code keeps rollback proofs on `fresh=True` (`transaction.py:410,419`). The spine does not pin
  this, so an implementer chasing the new AD-24 overhead budget may route the 13 s fresh proof
  through the cache.

**Proposed fix.** In AD-6:
- Reuse a link entry only for a plain single link (no array, no subname, linked object in the same
  document). The key is linked-object entry + `LinkPlacement`/`Placement` + `ScaleVector` +
  `LinkTransform`. Every other link is recomputed each call.
- Add: "Rollback proofs and undo proofs never read the entry cache (`fresh=True`)."

### F8 — medium — AD-5: unverified-set lifecycle, membership and the closer's own protocol are undefined

**Quote (AD-5):** "the objects it touched join the document's **unverified set**, owned by the
`documents` use case … `document_recompute` closes the set: recompute plus the full post-verify
over the unverified set, report, roll back nothing, clear the objects that pass."

**Problem.**
- **Membership.** It is unclear whether "touched" means the op's own objects or also their
  dependents, which also get stale geometry. `post_verify`'s `touched` is the op's own list
  (`transaction.py` `post_verify` docstring).
- **Lifecycle not stated:**
  - `document_undo` of a `recompute: false` op;
  - a passing recomputing mutation (does it clear the objects it rebuilt?);
  - `script_exec` with default recompute, which runs no post-verify, so it must not clear;
  - `document_close`;
  - the snapshot-restore path, which swaps the document object;
  - a headless worker restart.
- FreeCAD saves `Touched="1"` in `Document.xml` (`src/App/Document.cpp:1441-1442`). After
  save and reopen the stale objects stay touched, but an in-memory set is empty.
- **The closer.** Today `document_recompute` runs a bare `document.recompute()` with no transaction
  (`usecases/documents.py:578-595`). The rule does not say whether the closer opens a bridge
  transaction (AD-5: "no mutation outside a bridge transaction"), writes an audit record (AD-17),
  or which status it returns on failures (`RECOMPUTE_ERROR` vs `SPEC_FAILED`).
- **The TNP audit.** AD-7 needs `snapshot_references` from *before* the change. The closer runs
  the audit "over the unverified set" but the spine does not keep that baseline from the first
  `recompute: false` op.
- **`script_exec`.** It already has `recompute: false` with no set. The memlog lists "two meanings
  of recompute:false" as a prevented divergence, yet the spine keeps two meanings without saying so.

**Proposed fix.** One paragraph in AD-5:
- Membership = op objects plus their recompute dependents.
- The set is seeded on open from objects whose `State` holds `Touched`, and carried across
  snapshot restore.
- `document_undo` removes the members of the undone op. Only the closer clears members, plus the
  F1 auto-closer.
- `script_exec` `recompute: false` adds its changed objects to the set too, or the spine states
  in one sentence that it does not.
- The closer runs inside a bridge transaction with an audit record, returns `RECOMPUTE_ERROR` when
  any member fails, and audits TNP against the reference snapshot kept per member at first entry.

### F9 — medium — AD-11 / AD-13: the move to 26.3 has no re-baseline rule and an unverified container path

**Quote (AD-11):** "Supported: FreeCAD 26.3.x only (blocking CI and the UAT container …) … New
fixtures are authored on 26.3; a fixture authored on 1.1 is loaded and re-saved on 26.3 before it
serves as a reference." **(AD-13):** "committed reference frame on the supported build".

**Problem.**
- **Fixtures and CI.** 132 committed `.FCStd` fixtures exist under `benchmarks/` and `tests/`.
  CI checks resolved anchor frames against the "committed 1.1.x reference" (`ci.yml:128-142`,
  `--leg 1.1.x`, G3.E.3). Moving the references to 26.3 is the "frame that moves after a FreeCAD
  update" that AD-13 exists to catch. The spine gives no rule for the one-time re-baseline: diff
  the old and new frames, review the diff, then commit. Without it the re-save hides any real move.
- **Sealed held-out set.** "Re-saved before it serves as a reference" would open the sealed
  held-out set (AD-13). This is latent: `benchmarks/heldout/` is empty today.
- **UAT container.** It pins `FreeCAD_1.1.4-Linux-x86_64-py311.AppImage` and swaps in Qt 6.8.3
  libraries with the AT-SPI bridge (`tests/close-loop/docker/Dockerfile:8,63`). The spine cites a
  26.3 AppImage with no `py311` tag. Two things are unverified: which Python that AppImage bundles,
  and whether the AT-SPI library swap still matches its Qt. The UAT container is listed as
  blocking, but nothing gates the migration.
- **Fine-grained recompute.** "Fine-grained recompute … is relied on" is not enforceable. An
  operator can turn the preference off.

**Proposed fix.**
- AD-13: a supported-version move re-baselines reference frames in one reviewed commit with a
  frame-diff report. A non-zero diff is investigated before commit. Held-out fixtures are
  re-saved only inside `gate run --exit`.
- AD-11: the container moves to 26.3 after the AT-SPI swap is re-proven on its Qt. Until then
  UAT on 26.3 is `NOT RUN`, or put this in Deferred with the trigger.
- AD-11: at bridge start, read `FineGrainedRecompute` and log one `addon.log` line when it is
  off. Do not fail.

### F10 — medium — AD-37: the cache replays state that the Conventions say is read per call

**Quote (AD-37):** "unchanged → answer from cache".

**Problem.**
- **Rounding.** The Numbers convention says floats are rounded to `Decimals`, "read on every
  call", and `RoundToDisplay` is per call. A cached reply carries the old rounding.
- **Framing.** AD-32 `framing` blocks depend on the camera. A camera move does not bump the App
  document counter.
- **Run id.** AD-17 threads `run_id` through every envelope, so a cached envelope carries the old
  run's id.
- **Cache key.** The rule does not say the key includes all params.
- **Miss while busy.** No rule says what happens on a cache miss while FreeCAD is busy: queue, or
  `bridge.busy`.
- **Field ownership.** No contract owns `stale_possible`, its age, or its counter fields (AD-28:
  "an adapter never hand-writes a field contracts do not define").
- **`readOnlyHint` set.** "Every read tool" is not a list. `query_screenshot` writes a file, and
  `preview_dry_run` creates a TempDoc.

**Proposed fix.** In AD-37:
- The cache stores the structured facts only. The proxy re-renders rounding, `run_id` and banner
  per call. The framing block is never served from cache.
- The key is `(tool, full params)`.
- A miss while busy forwards and queues under AD-27.
- `stale_possible`, `cache_age_s` and `doc_counter` are optional envelope fields in `contracts/`.
- Name the `readOnlyHint` tool list.

### F11 — medium — AD-24: the overhead budget has no named reference document, host or interim state

**Quote (AD-24):** "on one fixed reference document … The number is set from the first measurement
after the AD-5/AD-6 overhead changes ship".

**Problem.**
- The measurements behind the amendment come from a user file (`sherpa-pico-sensor.FCStd`). A
  gate reference must be a shipped fixture with provenance (AD-16). To test what the budget exists
  to protect, it must hold `App::Link` objects and a heavy boolean, or the link cache and snapshot
  format go untested.
- Host is not fixed: headless H1, or the GUI host with marshal cost.
- Until the number is set the budget leg does not exist, and this is not listed in Deferred.
- The rule does not say where the number lives (`gate.yaml`?).

**Proposed fix.**
- Name the fixture class: a shipped, provenance-recorded document with at least one plain
  `App::Link` and one boolean of at least N faces.
- Fix the host: the H1 headless host, the gate default.
- Record the number in the gate's `gate.yaml`.
- Add a Deferred row with the trigger "first measurement after AD-5/AD-6 changes ship".

### F12 — medium — Operator settings for the change are half-named; a memlog assumption became a rule

**Quote (AD-27):** "queue limit (default 60 s, operator-configurable)" · **(AD-4):** "capped by an
operator maximum (preference, `FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT`, default 600 s)".

**Problem.**
- The queue-limit setting has no env var or preference key.
- The script-exec cap has an env var but no preference key.
- The Conventions `Config` row lists every operator setting and was not updated.
  `usecases/operator_settings.resolve_env_overlay` is "the one rule", so implementers will invent
  names.
- The memlog tags "queue-wait limit default 60 s … progress interval 5 s" as `[ASSUMPTION] …
  Confirm at spine review`. The spine states both as fixed values with no marker.

**Proposed fix.**
- Name `FREECAD_BUDDY_QUEUE_LIMIT_S` / preference `QueueLimitSeconds`, and preference
  `ScriptExecMaxTimeout`. Add both to the Conventions `Config` row.
- Either confirm the 60 s and 5 s values in the memlog or mark them provisional in AD-27.

### F13 — low — AD-27: two words for the post-timeout state; overlapping data flags

**Problem.**
- The amendment says "no quarantine and no document-suspect mark". The spine defines only
  "quarantined": refuse every call with `TIMEOUT`. The code has the second term: a per-document
  mark that refuses mutations with `INVALID_INPUT` (`rpc_listener.py:468-472` "document-suspect: a
  prior call timed out on this document").
- `started: false` sits next to the existing `detail.data.maybe_still_running`
  (`rpc_client.py:117`) and `marshal_timeout` (`rpc_listener.py:505`) with no stated relation.

**Fix.**
- Reconcile the vocabulary in AD-27: one name, and one refusal status.
- State that `detail.data.started: false` implies `maybe_still_running: false`.

### F14 — low — AD-5 snapshot: "low CompressionLevel" has no number; restore is not required on the error path

**Fix.** State the level (the memlog measured level 1). Require the two parameters to be restored
in `finally`, so a `saveCopy` that raises cannot leave the operator's `SaveBinaryBrep` or
`CompressionLevel` changed.

### F15 — low — Memlog content that did not land in the spine text

- The direction "User accepted the risk that recompute:false leaves committed but unverified edits;
  mitigation is visibility" is not recorded in AD-5. AD-4 records its accepted risk inline; AD-5
  should do the same.
- "Additive fields only (AD-28)" for the unverified-set, frozen-list and batch result fields is not
  stated.
- No new RPC frame or method is flagged as an AD-28 `contract_version` bump. The F2 probe and the
  F4 started signal both need one.

### F16 — low — Design-doc propagation and client configuration

- The memlog names `verification-design`, `integration-mcp-freecad` and `mcp-tools-design` as
  deliverables. None is modified (`git status`). The last update had the same drift, which the
  existing Deferred row "`design/` docs carry viewport/framing drift" records. Add a row for this
  change, or update the docs before stories.
- Research solution 6 also lists client-side settings: per-server MCP `timeout` and Claude Code
  auto-background at 120 s (`CLAUDE_CODE_MCP_AUTO_BACKGROUND_MS`). Progress notifications do not
  stop auto-backgrounding. These are neither decided (integration-mcp-clients) nor deferred.

### F17 — low — AD-38: per-mutation cost and edits on frozen objects

- Listing frozen objects in every mutation result scans every object's status on each call.
  Include this in the AD-24 overhead measurement.
- A typed edit on a frozen object meets read-only properties, and `onBeforeChange` returns early
  for frozen objects (`DocumentObject.cpp:1037`). Fix a refusal: `INVALID_INPUT`, `detail.code`
  `feature.frozen`, object named. Without it the failure falls into the generic rollback path.

## Memlog → spine landing check

| Memlog decision (2026-12-09) | Landed | Note |
|---|---|---|
| AD-5 snapshot format (option A) | yes | level unnumbered (F14) |
| AD-6 link cache, mass props kept | yes | key incomplete (F7) |
| New batch AD | yes (AD-36) | spine adds `document_*` and batch-in-batch exclusions; consistent |
| AD-5 `recompute: false` + unverified set + closer | yes | "Additive fields only" missing (F15); protocol gaps (F1, F8) |
| Accepted risk of unverified edits | **no** | F15 |
| AD-37 proxy read cache | yes | F2, F10 |
| AD-27 queue + run limits, `bridge.busy`, progress | yes | F4, F13 |
| AD-4 `timeout_s` | yes | AD-27 does not link `timeout_s` as the exec run limit (F4) |
| `[ASSUMPTION]` 60 s / 5 s | landed as fact | F12 |
| AD-11 26.3 only | yes | F9 |
| AD-38 freeze, worker deferred | yes | memlog says "selection-scoped"; spine drops it (F3) |
| Worker bake deferred | yes | Deferred row present |
| AD-24 overhead gate | yes | F11 |

## Operational envelope check

| Area | State | Finding |
|---|---|---|
| UAT container | decided (26.3), migration path unverified | F9 |
| CI legs | decided (`ci.yml` 26.3, canary unchanged); re-baseline undecided | F9 |
| GUI-only tools in CI | AD-38 tools are unregistered headless, so CI (`FreeCADCmd`) cannot run them. No rule says they are UAT-only. | add one line to AD-38 |
| Operator settings | partly named | F12 |
| Client config | neither decided nor deferred | F16 |

## Cross-AD interaction summary

| Pair | Result |
|---|---|
| AD-5 amend × AD-5 rollback proof | contradiction (F1) |
| AD-37 × AD-26 / AD-2 / AD-28 | rule needs a channel AD-26 refuses and a wire change AD-28 governs (F2) |
| AD-38 × AD-5 / AD-10 / AD-36 / AD-33 | transaction model undecided; GUI command opens its own transaction (F3) |
| AD-27 amend × AD-2 | in-FreeCAD queue check impossible during GIL hold (F4) |
| AD-27 amend × AD-17 / AD-28 | no new status member: consistent. New `data.started` overlaps existing flags (F13) |
| AD-5 amend × AD-9 / AD-13 / AD-17 | stale geometry passes export and verify (F5) |
| AD-36 × AD-10 / AD-20 | per-step `confirm`/`doc` conflict (F6) |
| AD-6 amend × AD-24 | budget pressure may move proofs onto the cache (F7) |
| AD-37 × AD-32 / Conventions Numbers / AD-17 `run_id` | replay of per-call state (F10) |
| AD-25 | no conflict. The snapshot stays `.FCStd` in `snap/`; the binary BRep changes only the content. |
| AD-20 | no conflict. A batch is one writer. |

## What this review verified and what it did not

Verified by reading the code or the FreeCAD source:
- listener serial model and second-client refusal;
- proxy lock and 130 s read timeout;
- `fresh=True` rollback proofs and cached undo fingerprints;
- bare `document_recompute`;
- `Std_ToggleFreeze` body;
- `getStatusString` "Freezed" and its Python binding;
- `Touched`/`Freeze` persistence in `Document.xml`;
- `SaveBinaryBrep`/`CompressionLevel` read at save;
- container AppImage pin and CI leg.

Not verified:
- FreeCAD source read is main `4fc66f7` (2026-12-08), not the 26.3 tag. Confirm
  `getStatusString`/`"Freezed"` there.
- The F1 failure chain is derived from the code path, not reproduced live.
- Bundled Python and Qt version of the 26.3 AppImage.
- Whether a frozen object is left `Touched` after an upstream change. If it is, the current
  `_RECOMPUTE_ERROR_STATES` (`usecases/documents.py:206`, which includes `"Touched"`) would fail
  every `document_recompute` on a document with frozen objects. Check before AD-38 ships.
