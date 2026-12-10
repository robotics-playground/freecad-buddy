# Story 14.7a: red team

Target: `f57cd343...ff23133d` (branch `feat/gui-responsiveness-14-7`), round-2 commits `4961019c` and `ff23133d` first.
Method: `bmad-code-review` adversarial pass, done by one agent on an export at `ff23133d`.
Out of scope (not reported again): the items in `build-14-7.md` and `review-ledger-14-7a.md`, decisions 4, 7, 38 and 39, and the 14.7b stale warnings.

## Reproduction set-up

- Export: `git archive ff23133d | tar -x -C <scratchpad>/rt-14-7a`.
- Scripts: `<scratchpad>/rtrepro/` (`fakes.py` and one `rt_*.py` per finding). Scratchpad is `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy--bmad-output-implementation-artifacts/6fb3b25f-efbe-43a0-af49-99cdeb49cea1/scratchpad`.
- Run: `FREECAD_BUDDY_WORKDIR=$PWD/wd PYTHONPATH=<export>/src uv run --project /Users/tannt/Work/GIT/Personal/Sources/freecad-buddy --no-sync python rt_<name>.py` from `rtrepro/`.
- `fakes.py` models only FreeCAD behaviour cited from `docs/references/FreeCAD`: `isValid()` tests only the Error bit (`App/DocumentObject.h:365-368`); `getStatusString()` order Error, Freezed, Touched (`App/DocumentObject.cpp:309-322`); recompute returns 0 and touches nothing under `SkipRecompute` (`App/Document.cpp:2889-2891`); recompute purges `Touch` of each object it rebuilds (`App/Document.cpp:2985`); save writes `Touched="1"` only for the `Touch` bit (`App/Document.cpp:1441-1443`), and open restores it only for those objects (`App/Document.cpp:1675-1677, 2354-2356`); the fingerprint hashes shapes only (AD-6).
- Baseline on the export: external suite 2189 passed, 6 skipped (the 3 host-environment files of `build-14-7.md` Appendix A left out); `gen_schemas.py --check`, `check_status_vocab.py`, `check_imports.py` OK.

## Reproduced

### RT-1 — high — Q4/Q5 — the close passes and empties the set when its recompute rebuilds nothing

- Code: `src/freecad_buddy/usecases/unverified.py:80-91` and `src/freecad_buddy/usecases/transaction.py:199-211`.

  ```python
  document.recompute()
  report = transaction.post_verify(document, handle, members, refs_before)
  ...
  if report["passed"]:
      registry.clear_unverified(handle, members)
  ```

  `post_verify` step 1 is `_invalid_objects`, which reads `obj.isValid()` (Error bit only). A member that is still `Touched` after the close's recompute is not a failure. `verify_recompute` and `document_recompute` treat the same state as an error (`documents.py:207`, "still Touched — a silent skip"). The close also ignores the `recompute()` return value.
- Trigger: the document has `SkipRecompute` set (GUI **Std_ToggleSkipRecompute**, or `doc.RecomputesFrozen = True` from `script_exec`; `App/DocumentPyImp.cpp:1037-1045`). `Document::recompute` then returns 0 and rebuilds nothing (`App/Document.cpp:2889-2891`). A person who aborts a long recompute (`CanAbortRecompute`, `App/Document.cpp:2935-2946`, exception caught at `:3016`) leaves the same state. CAP-5 exists for heavy documents, where both triggers are most likely.
- Escape: a `recompute: false` edit commits, joins the set, the close "passes" without any rebuild, and the set is emptied. Every later result reports `unverified: []`. The new object never computed (null shape), so `_shape_bearing` skips its `verify_shape`. No `post_verify` ever checked the edit. The full bracket has the same blind spot for its own recompute (pre-existing), but the close is the step that throws away the set.
- Reproduction: `rt_skip_recompute.py`.
- Output:

  ```
  set before close: ['Pad']
  close refusal: None
  set after close: []
  Pad State after close: ['Touched'] | recomputes run: 0
  transactions: [('open', 'close unverified'), ('commit',)]
  verify_recompute status: RECOMPUTE_ERROR ['Pad: Touched']
  ```

  The close passes. `verify_recompute` on the same document fails on the same object.
- infc test to add (FreeCAD confirmation): `test_should_refuse_when_a_member_is_still_touched_after_the_close`: deferred box `BoxA` with `Length = 0` (the fixture's `break_box`), then `self.document().RecomputesFrozen = True`, then a recomputing `_box(..., "BoxB")`. Expect `unverified.close_failed` and `BoxA` still in the set. Today it is expected to pass the close and empty the set.

### RT-2 — high — Q2 — a deferred fillet or chamfer leaves the set without a check after save, close and reopen

- Code: `src/freecad_buddy/usecases/features.py:1736` (the dress-up op recomputes the whole document inside the deferred bracket) and `src/freecad_buddy/usecases/documents.py:512-514, 584` (the open seed reads `Touched` only).

  ```python
  feature.Base = (base_obj, subelements)
  apply_sizes(feature)
  document.recompute()
  ```

  ```python
  def reseed_unverified(self, handle: str) -> None:
      self.set_unverified(handle, touched_objects(self._by_handle[handle]))
  ```

- Mechanism: the op's recompute purges the `Touch` bit of the new fillet (`App/Document.cpp:2985`). The bracket then commits it with the deferred block, and `record_result` adds it to the registry set from `touched`. The registry set lives only in memory. The file records only FreeCAD's `Touch` bit (`App/Document.cpp:1441`). So `document_save` + `document_close` + `document_open` (or a GUI close and a `document_list` adopt) re-seeds the set without the fillet.
- Escape: the fillet never had `verify_shape` or the TNP audit (only `_check_dressed_every_edge`). After the reopen every result reports it as verified (`unverified` does not list it). An ordinary deferred edit (still `Touched`) survives the same path.
- Reproduction: `rt_fillet_reopen.py`.
- Output:

  ```
  set before save: ['Box', 'Fillet']
  set after reopen: ['Box']
  ```

- infc test to add: `test_should_keep_a_deferred_fillet_unverified_when_the_document_is_reopened`: `self.block()`, deferred `feature_fillet` (`recompute=False`), assert `"Touched"` state of the fillet (expected absent today), `document_save` to a scratch path, `document_close`, `document_open`, assert the fillet is in `unverified`.

### RT-3 — medium — Q6 — the rollback proof of a failed deferred edit cannot fail for a property-only change

- Code: `src/freecad_buddy/usecases/transaction.py:428-433`.

  ```python
  record = fingerprint(document, fresh=True)
  if (
      fingerprints_equal(record, fp_before)
      or (undo_enabled and massprops_equal(record, fp_before))
  ) and state_restored(document):
      return document, "rolled_back_verified", record
  ```

- Mechanism: the fingerprint hashes shapes only (AD-6). A `recompute: false` op that writes a property (`feature_set_parameters`, every `sketch_*` edit, `feature_set_expression`) and then raises changes no shape, because nothing recomputes. So digest equality holds whether the abort restored the property or not. Only `feature_parameters_define`, `document_object_delete` and `feature_part_boolean` pass a `state_probe` (`features.py:3319, 4099, 4553`). The proof therefore cannot detect the one case it exists for: an abort that restored nothing (undo unavailable, `shim.enable_undo` read-back 0; or FreeCAD #6031 at the transaction boundary). The recomputing bracket does detect it, because the recompute turns the leftover property into a shape change and the snapshot restore runs.
- Consequence: the result says `rolled_back: true`, `rolled_back_verified`, the edit does not join the set (`unverified.py:140`), and the leftover write is rebuilt later inside another call's bracket.
- Reproduction: `rt_deferred_rollback.py` (real `run_mutation`; fake document whose `UndoMode` setter is ignored, so the abort restores nothing).
- Output:

  ```
  deferred: status=SPEC_FAILED rolled_back=True proof=rolled_back_verified Pad.Length in returned doc=99.0
  recomputing: status=SPEC_FAILED rolled_back=True proof=rolled_back_via_snapshot Pad.Length in returned doc=10.0
  ```

- Test gap: the infc test `test_should_roll_back_by_digest_equality_without_recompute_when_a_deferred_edit_fails` plants a failure in a creation, so the object-name set already moves the digest. No test covers a property-only deferred failure. infc test to add: deferred `feature_set_parameters` on a pad length with the op patched to raise after the write and `document.abortTransaction` patched to a no-op; expect `rolled_back_via_snapshot` (or an unproven rollback), never `rolled_back_verified`.

### RT-4 — medium — Q4 (contract AD-37, AD-10) — `preview_dry_run` is published read-only but commits on the live document

- Code: `src/freecad_buddy/usecases/preview.py:464-471` and `src/freecad_buddy/hosts/tool_catalog.py:1396-1404` (`mutating=False`, so `readOnlyHint: true`).

  ```python
  needs_close = unverified.needs_close(tool, not deferred_apply)

  def prepare(h: str, d: object) -> tuple[str, object, ResultEnvelope | None, list[str]]:
      refusal = unverified.close_unverified(registry, h, d) if needs_close else None
  ```

- Problem: the close recomputes the live document (it rebuilds the deferred objects, so their shapes change) and commits a `close unverified` undo entry. AD-37 prevents "a mutating tool advertised as read-only". Decision 4 and AD-5 exempt only `verify_sketch` and `verify_recompute`; AD-5 does not list `preview_dry_run` as a close site at all (it recomputes only its copy). The new description says "The live document's geometry is never changed", which is false whenever the close rebuilds a member.
- Reproduction: `rt_preview_readonly.py` (real `preview_dry_run`, stopped right after the close step).
- Output:

  ```
  preview_dry_run mutating: False -> readOnlyHint: True
  live transactions: [('open', 'close unverified'), ('commit',)]
  live recomputes: 1 | BoxA State: []
  ```

- Needs a decision (leader or user): extend decision 4 to `preview_dry_run` and fix the description, or publish it with `readOnlyHint: false`.

### RT-5 — low — Q8 — two more error-state copies still count a frozen `Touched` object as an error

- Code: `src/freecad_buddy/usecases/preview.py:198` (`_ERROR_STATES`, used by `_error_sweep` for `pre_existing_errors`) and `src/freecad_buddy/usecases/features.py:4432` (`_FAILED_STATES`, used by the `feature_part_boolean` input check at `:4389`). `build-14-7.md` names only the `screenshot.py:161` copy.
- Reproduction: `rt_frozen_copies.py`.
- Output:

  ```
  shim.is_frozen: True | documents.recompute_error_state: False
  preview._error_sweep (becomes pre_existing_errors): [{'object': 'BoxF', 'error': 'Freezed'}]
  feature_part_boolean precheck: PartToolRefusal part_boolean.untrusted_shape BoxF is ['Touched'], so the shape of BoxF may be out of date; recompute the document first
  ```

  The preview diff reports a frozen object as a pre-existing error. The boolean refusal may be correct policy for a stale frozen input, but its advice ("recompute the document first") does not rebuild a frozen object.

### RT-6 — low — Q5 — a close that fails on a non-validity check names every member as failing

- Code: `src/freecad_buddy/usecases/unverified.py:102-103`.

  ```python
  failing = [{"name": name, "status": status} for name, status in invalid_objects(document)]
  objects = failing or [{"name": name, "status": explanation or ""} for name in members]
  ```

- When `verify_sketch`, `verify_shape` or the TNP audit fails (no invalid object), `detail.objects` lists all members. data-contracts §3.1 says "the failing objects listed".
- Reproduction: `rt_refusal_objects.py` (`post_verify` stubbed with the message shape of `transaction.py:333-338`, Sketch only failing).
- Output: `detail.objects: ['BoxA', 'BoxB', 'Sketch']`.

## Not reproduced

These need FreeCAD. Each is low by the rule for claims without a run.

| Id | Q | Claim | Evidence | infc test to add |
| --- | --- | --- | --- | --- |
| NR-1 | Q4 | A recomputing call on document A rebuilds the unverified members of document B through a cross-document `App::Link`, inside A's bracket. The set is per handle, so B's set does not close first. A's rollback proof can then fail (B's rebuild cannot be aborted by A), and B's later close takes its TNP baseline after the rebuild, so a re-point that the deferred edit caused in B is not flagged. | Python `recompute()` passes `options = 0` (`App/DocumentPyImp.cpp:768-774`), so `getDependencyList` follows external links (`App/Document.cpp:2616, 2926`). | Two documents; B: deferred box `BoxB` (`recompute=False`); A: `App::Link` to `B#BoxB` made with `script_exec`; recomputing `_box` on A. Assert `BoxB` is still `Touched` after A's call. |
| NR-2 | Q4 | The close takes its TNP baseline after any out-of-band recompute (a `script_exec` with `recompute: false` that calls `doc.recompute()`, a GUI recompute). A re-point caused by a deferred edit is then invisible to the close. | `unverified.py:79` reads `refs_before` at close time, after the rebuild. | Deferred pad length change that re-points a fillet edge; `script_exec(code="App.getDocument(...).recompute()", recompute=False)`; recomputing edit. Expect the close to flag `REPOINTED`. |
| NR-3 | Q4 | A person aborts the close's recompute from the progress dialog: same state as RT-1 (members stay `Touched`, close passes). | `App/Document.cpp:2935-2946, 3016`. | Covered by the RT-1 test; no separate test. |

## Checked and holding

- Every typed tool passes its own name to `needs_close` (AST walk of `features.py`, `sketches.py`: 26 calls, names match the catalog).
- All bridge `recompute()` sites outside `run_mutation` close first, except `document_undo` (AD-5 exception) and the TempDoc / scratch documents.
- Set pruning: `unverified()` intersects with live `Objects`; `_release` and `_prune_closed` drop the set; snapshot restore keeps names; the gate fingerprint follows the close under one registry lock.
- `getStatusString()` reports `Freezed` before `Touched` (`App/DocumentObject.cpp:315-320`), so `shim.is_frozen` is correct.
- Wire: `deferred` only on `PostVerifyBlock`; `unverified` and `frozen` additive on `MutationBlock`; still `fcb.mutation/2`; no new status; `gen_schemas --check` OK.

## Verdict

**FAIL.** RT-1 and RT-2 each let a committed `recompute: false` edit leave the unverified set with no check while results report an empty set.
