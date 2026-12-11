# Red team 14-8d — written references read only for touched owners

- Change: `7ca3e996...6d4f0876`, `src/freecad_buddy/usecases/transaction.py:386-395`
  (`_written_references`) and `:416` (`recompute_and_verify`).
- Own export: `git archive 6d4f0876` (`rt-14-8d`) and `git archive 7ca3e996 src` (`rt-14-8d-old`)
  in the scratchpad. Both removed after the run.
- Script: `/private/tmp/claude-1803062617/-Users-tannt-Work-GIT-Personal-Sources-freecad-buddy--bmad-output-implementation-artifacts/783f1dc6-0333-4dbc-bdd1-554b3cae0b1f/scratchpad/rt4/repro.py`.
  It runs the real `transaction.recompute_and_verify` and the real `tnp_guard` audit on a fake
  document. Only `shim.element_map_available` is patched (true).
- Host only. No FreeCAD, no container, no Docker, no cua.

## Method

1. Read the change, `tnp_guard.audit_references` / `_grade_record` / `_reference_findings`, the
   bracket (`transaction._bracket`), the batch step loop (`batch.py:319-360`), `step_mode.apply_step`,
   and every typed op that writes a link or an expression.
2. Proof by reading: for an owner not in `touched`, the new `written` record is the same dict as
   the `refs_before` record. In `_grade_record` (`tnp_guard.py:1059-1061`) the "intended" path then
   grades `record -> live`, the same as the non-intended path, and the count check can only be
   skipped when the entry values are equal, so the counts are equal too. An untouched owner is
   therefore graded as with no `written` reading at all: the strictest grade. A touched owner
   is read by the same `snapshot_references` call at the same moment as before. Record order does
   not matter: `_keyed` and `_position` group per `(owner, prop)`, and all records of one owner come
   from one source.
3. Fuzz (old vs new, same seeds): 3 owners, random entries (plain and mapped names), random writes
   by the op, random writes by the recompute, random `touched`, random recompute inside the op.

```
cases 4000 new passes where old failed: 0 []
new fails where old passed: 1000 by (unreported_op_write, inner_recompute): Counter({(True, True): 471, (True, False): 333, (False, True): 196})
differ with all op writes reported and no inner recompute: 0
```

The new code never commits what the old code refused. It differs only when the op writes an
unreported owner, or when the op recomputes inside itself.

4. Builder tests are real falsifiers. New tests run against the old `src`:

```
FAILED tests/external/test_document_batch_fake.py::test_Should_read_the_references_twice_per_step_and_once_to_start_When_the_batch_recomputes
FAILED tests/external/test_document_batch_fake.py::test_Should_refuse_the_batch_When_a_step_writes_a_reference_of_an_object_it_did_not_report
FAILED tests/external/test_mutation_contract.py::test_run_mutation_captures_the_written_references_before_recompute
3 failed, 79 passed in 0.27s
```

5. Host suite on the export: see "Suite" below.

## Attack results (weakening)

| Attack | Result |
|--------|--------|
| Untouched owner's baseline wrong at op start (single call) | Nothing writes between `refs_before` (`transaction.py:825`) and the op except `state_probe`, `saveCopy` and `openTransaction`. `Document::saveCopy` is `const` (`App/Document.cpp:1908`). Holds. |
| Handed-on batch baseline (`batch.py:327,349-351`) | It is the audit's `live` reading after the previous step's recompute. Between it and the next op only the step's precheck runs; prechecks only read (`probe_object` uses a scratch document, `shim.py:362-377`). A step with `run.last is None` changed nothing. Holds. |
| Deferred path, inline close | `recompute: false` never calls `recompute_and_verify`; the closes call `post_verify` with no `written` (`unverified.py:105-107`). Not affected. |
| Created objects | Not in `refs_before`, so the audit never grades them, before or after. No change. |
| Deleted owner not in `touched` | Its baseline record now sits in `written`. The delete excuse (`tnp_guard.py:1129`) does not read `written`; the removed-binding excuse needs the owner to exist. No change. `document_object_delete` reports every deleted Name anyway (`features.py:4096`). |
| Same Name deleted and created again | Single call: the new object is in `touched` and read fresh, as before. Batch: the next step's baseline no longer holds the old object. No change. |
| Touched owner hides a recompute drop | A touched owner is read the same way at the same moment as before. No change. |

## Attack results (false refusals)

Every op that writes a link or an expression reports the owner it writes:

| Tool | Write | Reported |
|------|-------|----------|
| `feature_pad`/`pocket` | `Profile`, `UpToFace` on the new feature (`features.py:613,620`) | `[feature, body, *hidden]` (`:626`) |
| `feature_revolve`/groove | `Profile`, `ReferenceAxis` (`:864-865`) | `:877` |
| `feature_loft` | `Profile`, `Sections` (`:1195-1196`) | `:1200` |
| `feature_sweep` | `Profile`, `Spine` (`:1389-1391`) | `:1394` |
| `feature_hole` | `Profile` (`:1524`) | `:1539` |
| `feature_fillet`/`chamfer` | `Base` (`:1758`) | `:1762` |
| `feature_pattern` | `Originals`, `Direction`/`Axis` (`:2089-2093`) | `:2112` |
| `feature_mirror` | `Originals`, `MirrorPlane` (`:2176-2177`) | `:2178` |
| `feature_datum` | `AttachmentSupport` (`:2270`) | `:2278` |
| `sketch_create` | `AttachmentSupport` (`sketches.py:751`) | `[name]`, checked equal to `sketch.Name` (`:739`) |
| `sketch_add_external_geometry` | `ExternalGeometry` (`sketches.py:1271`) | `:1272` |
| `feature_set_expression` | `setExpression` on `obj` (`features.py:3820`) | `obj.Name` whenever its bindings changed (`:3840`); every removed binding is on that owner |
| `feature_part_boolean` | `Base`/`Tool`/`Shapes` are `PropertyLink`/`LinkList`, not recorded | — |

### `script_exec`

`script_exec` (added on request): it is not on this path, so it has no touched list to check.

- `script_exec` runs its own bracket, `_run_bracket` (`script_exec.py:352-428`): fingerprint,
  `openTransaction`, `exec`, `_close_bracket` (recompute, commit). It never calls `run_mutation`,
  `recompute_and_verify`, `post_verify` or `tnp_guard`. Its only import from `transaction` is
  `_invalid_objects` (`script_exec.py:30`). Host check on the export:

```
$ grep -n "transaction\.\|tnp_guard\|run_mutation\|recompute_and_verify\|post_verify" src/freecad_buddy/usecases/script_exec.py
27:# A bytes-level hash of ``transaction.py`` pins the G2 ``run_mutation`` validator score
script_exec in step_op_table: False
script_exec in preview_op_table: False
```

- So a script that sets a sketch's `AttachmentSupport`, or any `App::PropertyLinkSub` on an
  object it did not create, gets no TNP audit, before or after this change. It cannot be falsely
  refused by the touched-only read. It is also not a batch step, so it cannot feed a step's baseline.
- Before a recomputing script runs, `close_unverified` (`unverified.py:68`, called at
  `script_exec.py:117`) grades the old unverified objects. It calls `post_verify` with no
  `written` reading, so it is not affected. After the script, the next typed call reads a fresh
  baseline (`transaction.py:825`), so the script's writes are that call's baseline, not its writes.
- No `script_exec` reproduction is needed beyond this: there is no audit to refuse with. A
  `script_exec` reference write is unaudited by design (AD-5 bracket, no post-verify); that is
  the same before and after `6d4f0876`.

FreeCAD side effects on other objects inside an op:

- `Body.addObject` (`PartDesign/App/Body.cpp:277-353`) relinks the next solid feature's
  `BaseFeature`, and a dress-up then moves its `Base` to the new target. That is a target change:
  `REPOINTED` before the written-value test (`tnp_guard.py:1027`), in the old and the new code.
- A `Label` write (`feature_set_parameters`) rewrites `<<Label>>` in other objects' expressions
  (`App/DocumentObject.cpp:1116`, `PropertyLinkBase::updateLabelReferences`). Reproduced: no
  refusal, old or new (`relabel` below). The expression text is not compared by the audit.
- `Body.removeObject` relinks only the next feature, which `_dependents` always puts in the delete
  set, because `BaseFeature` is in its `OutList`.

No false refusal found.

## Reproduced

### RT-8 — low — the change also closes an old excuse for a dress-up, with no test that pins it

- File: `src/freecad_buddy/usecases/transaction.py:386-395`; the cause is
  `src/freecad_buddy/usecases/features.py:1760` (`document.recompute()` inside the fillet and
  chamfer op).
- Before `6d4f0876`, `written` was read after the dress-up op, so after its inner recompute. For
  every owner the op did not report, the audit then graded only "after inner recompute -> after
  bracket recompute", which is no change. A reference the inner recompute dropped or re-pointed on
  another object (for example another Body's sketch with external geometry on this Body) was
  excused. A pad, which does not recompute in its op, is graded "baseline -> live" for the same
  owner and refused.
- Now the untouched owner is graded against the baseline: fillet and pad are equal. This is a
  fix, not a regression. But no test pins it: the builder's batch test covers only an unreported
  op write, and the fuzz shows 196 of 4000 cases that differ only by the inner recompute.
- Reproduction (`repro.py dressup`): `Sk2.ExternalGeometry = (Pad, [Edge1, Edge2])`; the op adds
  `Fillet`, calls `recompute()`, which sets `Sk2` to `[Edge1]`, and returns `["Fillet", "Body"]`.

```
== rt-14-8d-old
dressup (True, 'CLEAN', [])
== rt-14-8d
dressup (False, 'FLAGGED', ['Sk2.ExternalGeometry DROPPED'])
```

- Test to add (host): `Should refuse the mutation When an op that recomputes inside drops a
  reference of an object it did not report`, on `recompute_and_verify` directly.

### Controls (not findings)

```
== rt-14-8d-old
relabel (True, 'CLEAN', [])
unbind (True, 'CLEAN', [])
== rt-14-8d
relabel (True, 'CLEAN', [])
unbind (False, 'FLAGGED', ['Cyl.ExpressionEngine[Radius] BROKEN'])
```

- `relabel`: FreeCAD's label rewrite on an unreported owner is not refused. No false refusal.
- `unbind`: a binding removed on an unreported owner is now refused (stricter). No real tool does
  this: `feature_set_expression` reports the owner of every binding it removes.

## Not reproduced

- `script_exec` in real FreeCAD. The host check above shows it never reaches the audit. Infc test
  to add in `tests/infc/test_script_exec.py`: `Should commit When a script sets AttachmentSupport
  on a sketch it did not create`. Use a document with a Box and an unattached sketch `Sk`. Run
  `script_exec` with
  `Sk.AttachmentSupport = [(Box, ["Face6"])]; Sk.MapMode = "FlatFace"`. Expect `OK`, `changed`
  holds `Sk`, and no `mutation` block.

- RT-8 in real FreeCAD. Infc test to add in `tests/infc/test_feature_tools.py`: Body A with a pad;
  Body B with a sketch whose external geometry names an edge of A that the fillet removes; run
  `feature_fillet` on that edge in A. Expect `SPEC_FAILED` (or `BROKEN` from Layer 0) and a proven
  rollback, the same as a `feature_set_parameters` that removes that edge.
- A real FreeCAD side effect that writes a sub-element link on an object the op does not report,
  with the same target. None found in `PartDesign/App/Body.cpp`, `FeatureDressUp.cpp`,
  `FeatureSketchBased.cpp` or `App/PropertyLinks.cpp`. The reference source is FreeCAD main
  (Dec 2026), not 1.1.4; the 1.1.4 behavior of `onBaseFeatureRerouted` is not checked.
- `$Label.` sub-names in a link: a `Label` write rewrites them on other objects
  (`PropertyLinkBase::updateLabelReferences`). Then the entry name changes with the same target,
  and the new code grades it against the baseline. No typed tool writes such a sub-name; not tried.

## Suite

Host `pytest tests/external` on the `6d4f0876` export:

```
15 failed, 2383 passed, 6 skipped, 7 warnings in 103.66s
```

All 15 failures are in `test_fcb_cua_wrapper.py` and `test_fcb_py_wrapper.py`, which test the
container shell wrappers. Example: `assert '\\/repo\\/tests' == '/repo/tests'` (the wrapper's sed
escaping on the macOS host). The change does not touch them (`git diff --stat 7ca3e996 6d4f0876 --
tests/close-loop scripts` is empty). Without those two files:

```
2365 passed, 6 skipped, 7 warnings in 93.00s
```

This includes the RT-1 to RT-7 host tests in `test_document_batch_fake.py` and the batch tests.

## Verdict

**PASS.** No case found where the new reading commits what the old one refused (proof by
reading, and 4000 fuzz cases with 0). No real tool is falsely refused: every op that writes a link
or an expression reports its owner. The change is stricter in two ways: an unreported op write,
and a dress-up's inner recompute (RT-8, low, test gap). RT-1 to RT-7 are not touched by this change;
their host tests are green on the export.
