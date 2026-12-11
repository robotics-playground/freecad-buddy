---
title: 'Verification Subsystem Design — FreeCAD Buddy'
status: final
date: '2026-11-24'
ad-refs:
  primary: [AD-5, AD-6, AD-7, AD-8, AD-9, AD-13, AD-36, AD-38]
  secondary: [AD-1, AD-11, AD-12, AD-17, AD-19, AD-20, AD-27]
sources:
  - _bmad-output/planning-artifacts/research/technical-undo-transaction-geometry-hashing-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-tnp-post-mutation-reference-audit-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-sketch-dof-programmatic-query-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-geometry-to-spec-assertions-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-freecad-3mf-export-fidelity-research-2026-07-20.md
  - _bmad-output/planning-artifacts/research/technical-freecad-gui-freeze-mcp-performance-research-2026-12-09.md
---

# Verification Subsystem Design

Design for the verify-first core: the mutation protocol wrapper, `fingerprint()`, the TNP guard, `verify_sketch` / `verify_shape` / `verify_export_*`, and the Phase 3 assertion vocabulary. All implementations live in `usecases/` (AD-1); all report/verdict types live in `contracts/` and reuse `ResultEnvelope` / `ValidationReport` (AD-17). Code that runs inside the FreeCAD process is stdlib + FreeCAD API only (AD-12). Every tool call takes an explicit document handle — never `ActiveDocument` (AD-20).

---

## 1. Mutation Protocol (AD-5)

One wrapper — `run_mutation()` — is the only path any `sketch_*` / `feature_*` / `document_*` mutation tool executes through. A batch (§1.5) runs all its steps through one `run_mutation()` call. No mutation happens outside a bridge transaction; undo history is bridge-owned (AD-5, AD-20).

### 1.1 Design rules

| # | Rule | Rationale (research evidence) |
| --- | --- | --- |
| R1 | The bridge opens/commits transactions itself, always — including headless. | Headless `FreeCADCmd` opens no transactions on its own; without `openTransaction` undo is silently a no-op (`Document.cpp` `_checkTransaction`; UndoMode is a dead shim). |
| R2 | `doc.recompute()` after every `abortTransaction`/undo, before any verification. | Recompute is skipped during undo/rollback (`Document.cpp:2840`); undo pastes properties only. |
| R3 | `openTransaction` uses transaction id 0 (fresh id, single-document). Cross-document grouping is not used unless a future assembly feature deliberately requires it. | Non-zero ids group transactions across documents (undo together) — an unwanted side channel. |
| R4 | Rollback success is measured by re-hash, never assumed. | Bug #6031: undo can fail to restore the pre-`openTransaction` boundary; property restore is best-effort and swallows exceptions. |
| R5 | Never nest or leave transactions open. One transaction per tool call, opened and closed inside `run_mutation()`. | Opening a new transaction silently auto-commits a stray open one and wipes the redo stack; nesting is a #6031 trigger. |
| R6 | A `saveCopy` snapshot is taken before every mutation and deleted only after commit or verified rollback. It is written with the snapshot settings of §1.2.1. | Undo history is in-memory only, capped at 20 steps, and not trustworthy alone — the snapshot is the guaranteed restore path. |

### 1.1.1 Observe-only bracket (`script_exec`) — AD-5 exception

`script_exec` does not run through `run_mutation()`; it runs the observe-only bracket of AD-5 (mcp-tools-design.md §5 rule 4). R1 applies: the bridge opens the transaction itself, before the script runs. One transaction per call and a commit at the end also apply. The bracket recomputes after the script (unless the call sets `recompute: false`); this is the AD-5 step, not R2. When it will recompute, the bracket first runs the close of the unverified set (§1.4); a failed close returns `RECOMPUTE_ERROR`, `detail.code` `unverified.close_failed`, `detail.data.started: false`, and the script does not run. The result carries `unverified` and `frozen` (§1.4). R3 does not apply as written: FreeCAD's `openTransaction` sets an application-wide transaction, which also reaches other documents a script changes. After `commitTransaction` the bracket commits the application-level transaction when one is still open (a read-only script, or one that changed only another document, leaves it open), so the next change by any caller does not join it and take its name; the other document keeps one entry named after the script. R4 and R6 do not apply: for a call that finishes inside its time budget the bracket aborts nothing, proves no rollback and takes no `saveCopy` snapshot; a `TIMEOUT` follows AD-27. No post-verify and no TNP audit run. R5 holds only for the bridge transaction (a phase of the bracket that raises after the script leaves the changes in place and is reported as `exec.bracket_failed`): a script that opens its own transaction is tolerated, not nested, and it splits the undo history (FreeCAD commits the active transaction when a new one opens).

### 1.2 Wrapper pseudocode

```python
def run_mutation(doc, op, fp_before=None) -> ResultEnvelope:
    # --- pre-state capture (outside the transaction) ---
    # fp_before is the record the confirm gate took under the same lock; a preview's copy is
    # exempt from the gate and passes none, so the wrapper takes its own.
    # The caller ran close_unverified (§1.4) before the gate took fp_before.
    if fp_before is None:
        fp_before = fingerprint(doc)                  # AD-6, §2
    refs_before = snapshot_references(doc)            # AD-7, §3
    snap_path   = temp_snapshot_path(doc)             # reserved-prefix temp file
    with snapshot_save_settings():                    # §1.2.1: binary B-rep, low compression
        doc.saveCopy(snap_path)                       # R6: guaranteed fallback

    doc.openTransaction(f"buddy: {op.label}")         # R1, R3 (id 0 implicit), R5
    try:
        apply_typed_op(doc, op)                       # AD-4: typed ops only
        doc.recompute()
        report = post_verify(doc, op, refs_before)    # §1.3
        ok = report.passed
    except Exception as e:
        ok, report = False, error_report(e)

    if ok:
        doc.commitTransaction()
        delete(snap_path)
        return ok_envelope(report, fp_after=fingerprint(doc))

    # --- rollback with proof (R4) ---
    doc.abortTransaction()
    doc.recompute()                                   # R2
    fp_rolled = fingerprint(doc, fresh=True)          # every entry computed anew, §2
    # recompute after abort writes new B-rep bytes for restored shapes, so on a
    # large document the digest alone reports a false mismatch
    if fp_rolled == fp_before or massprops_equal(fp_rolled, fp_before):
        rollback = "rolled_back_verified"
    else:
        restore_from_snapshot(doc, snap_path)         # close + reopen from saveCopy
        doc.recompute()
        # reopen re-serializes every shape, so the digest never matches here;
        # the restore is proven on mass properties over the same object names
        fp_rolled = fingerprint(doc, fresh=True)
        assert massprops_equal(fp_rolled, fp_before), "ROLLBACK FAILED"
        rollback = "rolled_back_via_snapshot"
    delete(snap_path)
    return failed_envelope(report, rollback=rollback,
                           fp_after=fp_rolled)       # the proof's record, not a third hash
```

### 1.2.1 Snapshot write settings

`saveCopy` reads two parameters from `User parameter:BaseApp/Preferences/Document` (`Document::saveToFile`, `Document.cpp:1971,2041`): `CompressionLevel` (default 7) and `SaveBinaryBrep` (default false). `snapshot_save_settings()` sets `SaveBinaryBrep=true` and a low `CompressionLevel` only around the snapshot's `saveCopy` call. Before the call it reads the previous values. In a `finally` it writes them back, and it removes a key that was absent before. `document_save` therefore keeps the operator's own settings.

Measured on a copy of `sherpa-pico-sensor.FCStd`, FreeCAD 26.3 (performance research E4 and experiment 2): `saveCopy` took 4.7 s at level 7 and 1.9 s with `SaveBinaryBrep=true`. Level 1 with `SaveBinaryBrep=true` cut one `sketch_create` from 13.2 s to 9.3 s. In 293 real mutations no rollback used the snapshot, so the write speed matters more than the file size. Measure again before a change to these values.

### 1.3 `post_verify` composition

`post_verify` is the AD-5 checklist, in order (cheap → expensive), short-circuiting on first hard failure:

1. **Recompute clean** — no object with `not obj.isValid()`; collect `getStatusString()` per failed object.
2. **Shape validity** — `verify_shape` (§5) on every shape-bearing object the op touched.
3. **Sketch signal** — `verify_sketch` (§4) on every sketch the op touched, and on every sketch in the `OutList` of a touched object that is not a container (`PartDesign::Body`, `App::Part`); PASS per §4.2 (AD-8). A pad therefore grades the profile it consumes. Body membership alone never pulls a sketch in.
4. **TNP audit** — `audit_references(doc, refs_before)` (§3); any BROKEN/REPOINTED/DROPPED verdict fails.

The TNP audit runs on every path where the op returned, including a short-circuit at steps 1-3: its Layer-0 sweep reports each object a recompute broke as `BROKEN`. A path where the audit did not run (setup failure, op raised) reports the audit `UNSUPPORTED`, never `CLEAN` (AD-7).

"The op touched" means the objects the op reports. For a batch (§1.5) it is every object any step touched. For the close of the unverified set (§1.4) it is the members of the set that are not frozen (§1.6).

### 1.4 `recompute: false` and the unverified set (AD-5)

A typed mutation called with `recompute: false` runs a short bracket: gate fingerprint, snapshot, `openTransaction`, op, `commitTransaction`. It runs no `recompute()` and no `post_verify`. Its result keeps the required `post_verify` block, marked with the additive field `deferred: true` (AD-28; data-contracts-design §9.3): `recompute_clean: true`, `is_valid` and `fully_constrained` `"not_measured"`, `tnp_audit` the unrun audit block (`UNSUPPORTED`, §1.3), and `passed: true`. A reader checks `deferred` before it trusts `passed`. The objects the op touched join the document's **unverified set**; a frozen object never joins (§1.6). Accepted risk: these edits commit before any check passes. The mitigation is visibility, not prevention.

When the op fails on this path, the bridge aborts **without** the R2 recompute. Nothing was rebuilt, so the rollback proof is digest equality between `fp_before` and a fingerprint of the unrecomputed document. A recompute there would rebuild the other unverified objects inside the bracket and break the proof. A digest mismatch goes to the snapshot restore of §1.2.

The unverified set:

- The `documents` use case owns it. It is keyed by document handle: one set per open document.
- On open, the set is seeded with every object that FreeCAD saved as `Touched`.
- `document_undo` re-seeds the set from the objects left `Touched` after its own undo and recompute. It runs no close.
- Every mutation result, and the `script_exec`, `document_recompute` and `document_undo` results, carry the set as `unverified` and the frozen objects as `frozen`. Both are lists of object `Name`s, additive under AD-28.
- A member leaves the set only when a close passes for it. A frozen member stays (§1.6).

**The close.** `close_unverified(handle, doc)` runs when the set is not empty, at these points:

1. Before any recomputing mutation takes its gate fingerprint. A batch (§1.5) is a recomputing mutation.
2. Before a `recompute: false` mutation that reads the geometry of another object (a face or edge selector, a reference). The test is the same per-tool "reads geometry" flag that the batch uses, never a guess.
3. On demand, as `document_recompute`.
4. Before every other bridge path that calls `recompute()` outside `run_mutation`: `verify_sketch` (§4), `verify_recompute`, and the `script_exec` bracket when the call does not set `recompute: false` (§1.1.1). A failed close there returns the same `unverified.close_failed` refusal, and the check or the script does not run. `verify_sketch` and `verify_recompute` keep `readOnlyHint: true` (AD-37) although they may commit the `close unverified` transaction: the close settles only the agent's own earlier edits, and the call queue serializes calls. `document_undo` is the one exception (above).

```python
def close_unverified(handle, doc) -> ValidationReport:
    members = unverified[handle] - frozen_objects(doc)   # §1.6: FreeCAD never rebuilds these
    if not members:
        return passed_report()
    refs_before = snapshot_references(doc)               # AD-7, §3
    doc.openTransaction("close unverified")              # own transaction, own undo entry
    doc.recompute()
    report = post_verify(doc, members, refs_before)      # the full §1.3 checklist
    doc.commitTransaction()                              # pass or fail: nothing rolls back
    if report.passed:
        unverified[handle] -= members
    return report
```

The close takes no `saveCopy` snapshot and proves no rollback. It commits its transaction whether the checks pass or fail. The close and `document_recompute` skip frozen members: a frozen object left `Touched` is not an error. Implementation obligation: `_RECOMPUTE_ERROR_STATES` (`usecases/documents.py:206`) counts `Touched` as an error and must exclude frozen objects. When the close fails, the members stay in the set and the requested mutation is refused: `RECOMPUTE_ERROR`, `detail.code` `unverified.close_failed`, `detail.data.started: false`, with the failing objects listed. Nothing is rolled back. The agent fixes the objects or calls `document_undo`. The close runs inside the run budget of the call that triggered it; a `TIMEOUT` follows AD-27.

Why the close runs first: a recomputing mutation then never rebuilds unverified objects inside its own bracket. Without the close, the recompute after an abort (R2) would rebuild those objects too. Their shapes would differ from `fp_before`, and the rollback proof of §1.2 would fail on a document that rolled back correctly. A `recompute: false` op that reads geometry gets the close for a different reason: it must not read stale geometry.

### 1.5 Batch (AD-36)

The batch tool takes an ordered list of steps. Each step is `{tool, params}`: it names a typed mutating tool and carries exactly that tool's input schema. The whole batch is **one AD-5 mutation**: one gate, one snapshot, one transaction, one `post_verify` over every object the steps touched, and one fingerprint pair. `run_mutation()` applies the batch as its op:

```python
def batch_op(doc, steps) -> list[str]:                    # the op run_mutation applies
    touched, stale = [], False
    for index, step in enumerate(steps):
        if stale and reads_geometry(step.tool):           # per-tool flag, never a guess
            doc.recompute()
            stale = False
        try:
            names = apply_typed_op(doc, step, recompute=False)
        except Exception as error:
            raise StepFailed(index, error)                # whole batch aborts and rolls back
        read_written_references(doc, names)               # §3.2: before any recompute
        touched += names
        stale = True
    return touched                                        # run_mutation recomputes once at the end
```

- Steps skip their own `recompute()`. The batch recomputes before a step that reads geometry an earlier step produced or touched, and once at the end (the `recompute()` of §1.2).
- A batch with `recompute: false` skips only that final recompute and its `post_verify`. A geometry-reading step still gets its recompute first. The objects the steps touched join the unverified set (§1.4).
- The batch run budget is the sum of its steps' catalog budgets.
- Any step failure aborts and rolls back the whole batch through §1.2. The result names the failing step index and its error.
- The result lists one entry per step, in order, as `{tool, result}`: `result` is that tool's result payload without its mutation block.
- The TNP guard reads each step's written references right after that step returns, before any recompute the batch runs. A recompute in between would otherwise hide a silent edge drop (§3.2).
- `script_exec`, `preview_dry_run`, the `document_*` lifecycle tools, `feature_freeze` / `feature_unfreeze` and the batch tool itself are never steps.
- `doc`, `confirm` and `recompute` are batch-level fields. A step that carries one is `INVALID_INPUT`.
- Every name a step creates must be unique within the batch and unused in the document. The check runs before the batch starts, because FreeCAD silently renames a colliding name and a later step would then address the wrong object.

### 1.6 Frozen objects (AD-38)

`feature_freeze` and `feature_unfreeze` drive FreeCAD's `Std_ToggleFreeze`. Each call is its own audited step in FreeCAD's `Toggle freeze` transaction, outside the AD-5 bracket: no snapshot and no `post_verify`. It is never a batch step.

- **Detection.** One shim probe, `frozen_objects(doc)`: an object is frozen when `getStatusString()` returns `"Freezed"` (verified on FreeCAD 26.3). An object in error returns its error text first. The bridge reports that object as in error, not as frozen.
- **No rebuild.** FreeCAD never recomputes a frozen object (`DocumentObject::mustRecompute` is false under `ObjectStatus::Freeze`), so its shape can be out of date. The file saves the freeze (`Freeze="1"` in `Document.xml`).
- **Unverified set.** A frozen object never joins the set through a mutation, because its properties are read-only. An object already in the set when it is frozen stays there. The close and `document_recompute` skip it, because FreeCAD does not rebuild it, and a frozen object left `Touched` is not an error. It leaves the set at the first passing close after `feature_unfreeze`.
- **Rollback and undo.** Freeze state is a status bit, not a property. `abortTransaction` and `document_undo` do not revert it; only `feature_unfreeze` does. The recompute after an abort does not rebuild a frozen object either, so the rollback proof of §1.2 still compares like with like.
- **Fingerprint.** The fingerprint (§2) does not see freeze state. A freeze or unfreeze call alone does not change the digest. The rebuild that `feature_unfreeze` triggers can change it.
- **Reporting.** Every mutation result lists the frozen objects of its document in `frozen` (§1.4).

### 1.7 Stale-geometry warnings in `verify_*` and `export_*`

`verify_*` and `export_*` add a warning when an object in scope is in the unverified set (§1.4) or frozen (§1.6), because its shape can be out of date. The scope is the objects the call measures or writes, plus every object in their `OutListRecursive`. The warning names each such object and says whether it is unverified or frozen. The warning does not change the verdict.

---

## 2. `fingerprint()` (AD-6)

Exactly one implementation, in `usecases/fingerprint.py`. Document fingerprint = SHA-256 over per-object shape bytes (objects sorted by immutable `Name`) plus a quantized mass-property tuple as independent cross-oracle.

### 2.1 Serializer probe and tag

The serializer is shim-probed once per process (AD-11 capability probe, never version sniffing):

- `exportBinary(stream)` exposed to Python → serializer tag `exportBinary` (OCCT BinTools VERSION_3; byte-deterministic for an unchanged in-memory shape — positional ids, no pointer hash in the stream).
- else `exportBrep(stream)` (ASCII `BRepTools_ShapeSet`, same determinism argument) → serializer tag `exportBrep`. (Tag literals match `contracts/fingerprint.py` — data-contracts-design.md §9.)

Every `Fingerprint` value carries its serializer tag. **Comparing fingerprints across different tags is banned** — the comparison helper raises. Document-XML/FCStd hashing (random UUIDs, zip mtimes, build strings) and tessellation hashing (parallel, non-deterministic meshing) are banned as identity oracles.

### 2.2 Python sketch

```python
Q = 1e-6  # quantization step (spine convention)

def tensor_step(tensor):                                 # per object (AD-6)
    diagonal = [abs(c) for c in tensor[:3]]
    if not all(isfinite(c) for c in diagonal) or max(diagonal) == 0:
        return Q                                         # every component checked: max() skips nan
    return 10 ** (floor(log10(max(diagonal)) + 1e-9) - 9)   # + 1e-9: boundary off 10^k

def eigenvalues(tensor):                                 # cyclic Jacobi, never the closed form
    T = symmetric_3x3(tensor)
    for _ in range(50):                                  # bound: equal moments, non-finite input
        if T[0][1]*T[0][1] + T[0][2]*T[0][2] + T[1][2]*T[1][2] == 0:   # never ** (overflow)
            break
        for p, q in ((0, 1), (0, 2), (1, 2)):
            rotate_out(T, p, q)                          # Jacobi rotation: T[p][q] becomes 0
    return sorted(diagonal_of(T), reverse=True)

def _massprops(shape):
    bb = shape.BoundBox
    if shape.Solids:
        volume, com, tensor = from_solids(shape)         # tensor: 6 values about the COM;
                                                         #   per solid: CenterOfMass +
                                                         #   PrincipalProperties, parallel axis
        moments = eigenvalues(tensor)
    else:                                                # wire, face, shell; one-wire sketch
        volume, com = shape.Volume, center_of_mass(shape)    # when not exposed: centre of
                                                         #   optimalBoundingBox(False, False),
                                                         #   which ignores the display mesh
        moments = principal_moments(shape)               # PrincipalProperties, else matrix diagonal
        tensor = components(shape.MatrixOfInertia) if exposed else (0,) * 6
    t = (volume, shape.Area,
         bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax, *com)
    step = tensor_step(tensor)
    return (tuple(round(v / Q) * Q for v in t)
            + tuple(round(v / step) * step for v in (*moments, *tensor)))

def link_key(link, by_name):                                # §2.3
    target = link.LinkedObject
    if target is None or target.Document is not link.Document:
        return None                                          # other document: computed anew
    if target.Name not in by_name:
        return None                                          # no entry from this pass
    inputs = tuple((p, repr(link.getPropertyByName(p)))
                   for p in sorted(link.PropertiesList)
                   if not is_output(link, p))                # outputs such as Shape stay out
    return (by_name[target.Name], inputs)

def fingerprint(doc, fresh=False, link_cache=True) -> Fingerprint:
    previous = {} if fresh else CACHE.get(doc.Name, {})     # §2.3
    current, by_name = {}, {}
    for obj in links_after_targets(doc.Objects):             # a link after the object it points to
        shape = getattr(obj, "Shape", None)
        if shape is None:                                    # no Shape attribute: not hashed
            continue
        if shape.isNull():                                   # a null shape still enters the digest
            by_name[obj.Name] = (obj.Name, hashlib.sha256(b"").hexdigest(), ZERO_MASSPROPS)
            continue                                         # never cached
        cached = previous.get(obj.Name)
        if is_link(obj):                                     # Shape getter: a new shape per read
            key = link_key(obj, by_name)
            hit = (link_cache and key is not None
                   and cached is not None and cached.key == key)
        else:
            key = None
            hit = cached is not None and cached.shape.isEqual(shape)   # same TShape, location,
        if hit:                                                        #   orientation
            entry = cached.entry
        else:
            buf = io.BytesIO()
            serialize(shape, buf)                            # probed: exportBinary | exportBrep
            entry = (obj.Name,
                     hashlib.sha256(buf.getvalue()).hexdigest(),
                     _massprops(shape))                      # on every entry, cached or not
        current[obj.Name] = CacheItem(shape, key, entry)     # holds the TShape alive
        by_name[obj.Name] = entry
    CACHE[doc.Name] = current                                # replaced: removed objects drop out
    entries = [by_name[name] for name in sorted(by_name)]    # immutable Name order
    digest = hashlib.sha256(repr(entries).encode()).hexdigest()
    return Fingerprint(digest=digest, serializer=SERIALIZER_ID,
                       per_object=entries)                   # per-object detail = diff aid
```

The `+ 1e-9` in `tensor_step` moves each step boundary from `s = 10^k` to `s = 10^k·(1 − 2.3e-9)`. Round dimensions put `s` exactly on a power of ten (a 6 x 10 x 10 mm box has `s = 10000.0`); with the boundary there, last-bit jitter in `s` flips the step 10x and a no-op recompute changes the record.

A shape with no solids is covered by its own `MatrixOfInertia`. A sketch is covered only when its shape is a single wire: a sketch with several wires or with points builds a compound (`SketchObject.cpp:412,428`), which exposes no `MatrixOfInertia` and no `PrincipalProperties`, so it records zero moments and a zero tensor.

Limit: the tensor itself does not change, so the record stays equal, under a 180 degree rotation about a principal axis through the centre of mass, a point reflection through the centre of mass, a mirror through a plane through the centre of mass normal to a principal axis, any rotation of a solid with three equal moments (a cube, a sphere), and a rotation of an axisymmetric part about its axis. Mass properties cannot see these changes.

The eigenvalues come from cyclic Jacobi rotations. The trigonometric closed form is banned: with two equal moments (a cylinder, a revolved part) its `acos` near ±1 turns 2e-16 relative noise into an error of 0.86 on moments of 1.7e8, more than eight steps of 0.1. Jacobi stays below 1e-5 of the step for distinct, paired and triple moments.

The mass-property tuple is part of the digest material. Adding `inertia` and the per-object tensor step changed every digest: a digest stored under the earlier rule never matches a fresh one, and a stored record without `inertia` is never `massprops_equal` to anything.

Equality semantics: primary = digest equality (same serializer tag). The mass-property tuple is a cross-oracle: BRep-hash equality with mass-prop inequality (or vice versa) on a benchmark run is a validator bug and is investigated, not averaged away. The scope is *representation identity* (undo/rollback proof) — two independently rebuilt but geometrically equal shapes may hash differently, which is correct for this use.

Freeze state (AD-38) is not in the record. A frozen object enters it with the shape it holds, which can be out of date (§1.6).

A non-datum object whose `Shape` is null enters the record as `{name, brep_sha256: sha256(b""), massprops: <every field 0.0, quantum Q>}`, so a feature whose shape went null (a broken Tip) never hashes equal to its pre-mutation state. A real serialization is never empty, so that hash cannot match a real shape, and the field types stay `str` and `MassProps` under `fcb.fingerprint/1`. An object with no `Shape` attribute stays out. The abort path of §1.2 proves rollback by digest equality, else `massprops_equal` over the same object-name set, because the recompute after an abort writes new B-rep bytes for the shapes it rebuilds (33 objects on a copy of `kiwibox-drawer.FCStd`) while their geometry is unchanged. The snapshot-restore path proves it with `massprops_equal` only, because a reopened file re-serializes every shape and its B-rep bytes never match the in-memory shape they were saved from.

### 2.3 Entry cache

`fingerprint` keeps, per document `Name`, the last entry of each object together with the `TopoShape` it was computed from. An object reuses its cached entry when the cached shape `isEqual` the current one: same TShape, location and orientation. Any rebuild makes a new TShape and a `Placement` change makes a new location, so both compute the entry again. FreeCAD exposes no per-object recompute counter, and `hashCode` alone can collide when a freed TShape address is reused; the cache holds the shape, so its TShape stays alive and equality means identity.

**`App::Link` entries.** An `App::Link`'s `Shape` getter returns a new transformed shape on every read, so `isEqual` against the cached shape is always false. On the research document three links missed the cache on every call, and a cached fingerprint with nothing changed took 3.8 s instead of 0.00 s (performance research E4, experiment 1a). A link entry is therefore keyed by `link_key`:

- the linked object's entry **from the same pass**. Links are processed after the objects they point to (`links_after_targets`); the digest order stays the immutable `Name` order;
- the value of every one of the link's own input properties: placement, scale, `LinkTransform`, `ElementCount`, sub-element links and the rest. Every property except outputs such as `Shape` is in the key.

A link whose target lives in another document is computed anew on every pass. A link whose linked object has no entry from this pass (no linked object, an object with no `Shape`) also gets no key, and its entry is computed anew. A rebuild of the linked object changes its entry, and a change of any link input changes the key, so both compute the link entry again.

- Rollback proofs and the `document_undo` fingerprint check bypass the link cache: the proofs pass `fresh=True`, and the `document_undo` check passes `link_cache=False` for its before and after records. A proof is measured, never inferred from a key.
- Mass properties stay on every entry, link or not, because `changed` (AD-6) needs them to tell a real change from a rebuilt-but-equal shape.
- The link cache lives inside the one `fingerprint()` implementation. No caller keeps its own.
- The map for a document is replaced on every call, so a removed object drops out. A null shape is never cached.
- At most four documents are held, least recently used first out. Each held shape keeps its B-rep in memory.
- `fresh=True` computes every entry anew. The abort-path proof and the snapshot-restore proof of §1.2 use it.
- All callers run under the registry lock or on the GUI main thread, so the cache has no lock of its own.
- A cached entry keeps the bytes of its first fingerprint. A representation OCCT adds to the same TShape later — a triangulation from a render or `exportBinary`, the pcurves a pad attaches to its profile's edges — does not change the digest. The digest is more stable across renders and undo for it; the rollback proofs are fresh and fall back to `massprops_equal`, so they are unaffected.

---

## 3. TNP Guard (AD-7)

Bridge-side pair `snapshot_references(doc)` / `audit_references(doc, snapshot)` composing existing FreeCAD 1.x element-map signals. No C++ changes. Capability-gated: if the shim's `element_map_available()` probe fails, every reference verdict is `UNSUPPORTED` — never clean (AD-7).

### 3.1 Data model — what is captured per reference

`snapshot_references` walks every object and records one `RefRecord` per subelement link in each of the four reference-holding subsystems (all funnel through `PropertyLinkSub`/`PropertyLinkSubList` + shadow pairs, so one strategy covers all):

| Subsystem | Property | Captured per entry |
| --- | --- | --- |
| Sketcher external geometry | `SketchObject.ExternalGeometry` (LinkSubList) | owner `Name`, prop name, target object `Name`, `(mappedName, indexedName)` shadow pair, entry count |
| Attachment / datums | `AttachmentSupport` (LinkSubList) | same, plus resolved attachment placement |
| PartDesign profile / dressup | `Profile`, `Base` (LinkSub / LinkSubList) | same, plus entry count (dressup edge lists) |
| Expression engine | `ExpressionEngine` dependencies (`ObjectIdentifier`) | owner, expression path, referenced object/property names |

Per entry additionally: **resolution witness** — the resolved sub-shape's placement or element hash via `getSubObject` / `getElement(mapped, silent=True)`; and per owning `GeoFeature`: its **`ElementMapVersion`**.

```python
RefRecord = {
  "owner": str, "prop": str, "target": str,
  "entries": [ {"mapped": str, "indexed": str, "witness": WitnessHash} ],
  "element_map_version": str,
  "target_witness": WitnessHash | None,  # whole target shape: its support's position
}
```

`target_witness` is the witness (shape type plus bounding box) of the whole `target` shape. It records where the support object stood, so Layer 1 can tell an element that moved with its support from one that moved alone.

### 3.2 Audit layers

Run after mutate → recompute, in order:

- **Layer 0 — error sweep (cheap, hard-fail class).** `[(o.Name, o.getStatusString()) for o in doc.Objects if not o.isValid()]`. Catches missing external geometry (Sketcher `Missing` flag → recompute error), unresolvable attachments (`AttachEngineException`), broken expressions.
- **Layer 1 — mapped-name diff (the guard proper).** For each snapshotted entry:
  - subname now begins with `?` (`hasMissingElement`) or `getElement(mapped, silent=True)` returns null → **BROKEN**;
  - reference resolves but mapped name changed, or witness differs, while the reference was not the mutation's intended target → **REPOINTED** (silent re-point). A witness move alone is excused when FreeCAD itself calls it the same element — equal mapped name and equal history source on both sides, neither unreadable — and the target shape (the support) changed, and the element moved no farther than the support, in its direction (per axis, each signed shift of the element's two bounding-box faces lies in the range spanned by zero and both of the support's face shifts). Such an entry goes on to Layer 2. The main defence is the element count: an excuse needs the support to hold as many elements of the referenced type (`countElement`) before and after the op, because every positional name form renumbers only when the piece count changes; an unreadable count is not excused, and a reorder that keeps every count is the residual. A name that carries a positional piece counter is never excused: `;:M`, `;:MG`, `;:G`/`;:U` followed by an index or a hash id, `;D<hex>`, the pattern instance index `;_<n>` and `;:H,` (FreeCAD numbers split pieces by position, `ElementNamingUtils.h:67-70`, `TopoShapeExpansion.cpp:1768-1784`, `ElementMap.cpp:753`), and a bare `;:G`/`;:U` whose shape holds an indexed sibling after the same text; `;:G0` and a bare name without siblings stay eligible. The check also reads the whole lineage (`Part.Feature.getElementHistory(recursive=True)`): FreeCAD hashes older name parts (`ElementMap.cpp:668`), so a counter can sit two features behind the visible name; an unreadable lineage is not excused. A changed mapped name, a missing history, an unchanged support, or a NaN witness is never excused. An element that moves farther than its whole support stays **REPOINTED** (accepted residual). The opposite residual is also accepted: a tampered witness that keeps the mapped name and history source and moves inside the range the support's two face shifts span is excused. The history source is decoded from the mapped name, so it adds no separate protection;
  - a LinkSubList lost entries vs snapshot → **DROPPED** (the `FeatureDressUp.getContinuousEdges` silent-drop trap — count comparison is mandatory, `Error` status alone misses it);
  - otherwise **PASS**.
- **Layer 2 — history cross-check (only where Layer 1 is ambiguous).** `TopoShape.getElementHistory(mapped)` — the current element must descend from the same source tag/element as pre-mutation. Divergent history on an unchanged reference = REPOINTED even when witnesses coincide.

**"The mutation's intended target" means the reference the op itself assigned — not every
reference owned by an object the op touched.** The guard captures each reference's value
immediately after the op returns and before `recompute()`, and exempts a reference only when its
post-op value is the one the op wrote. Object identity must never be the exemption test: a
mutation tool reports the feature it created in its touched set, so an owner-level exemption
would clear every reference that feature owns — including ones the op never wrote. That would
disable the DROPPED count comparison for `feature_fillet`, whose `Base` LinkSubList is owned by
the very feature the op reports, and the count comparison is the only detector for the silent-drop
trap it is meant to catch.

### 3.3 Verdict shape

Per reference: `{owner, prop, mapped_before, state_after, verdict: PASS|BROKEN|REPOINTED|DROPPED|UNSUPPORTED, layer: 0|1|2, detail}`. Aggregate verdict feeds `post_verify` (§1.3): any non-PASS (other than re-baselined, below) → mutation fails and rolls back. Every audit report records the `ElementMapVersion` banner (spine conventions).

On the wire (tool results) the audit is summarized per the spine Tool-results convention: `{status, element_map_version, counts: {<verdict>: n}, findings: [non-PASS only]}`. The full per-reference list is computed and used for the aggregate verdict exactly as above; only the PASS entries are not serialized.

### 3.4 `ElementMapVersion` re-baseline rule

If an owner's `ElementMapVersion` differs from its snapshot value, all mapped names under it may legitimately re-hash (shape-build logic changed, e.g. FreeCAD upgrade). Verdict for those entries is **RE-BASELINED**, the snapshot is re-taken, and the audit does **not** fail — a version bump re-baselines, it never fails (AD-7). RE-BASELINED entries are still reported so drift is visible.

---

## 4. `verify_sketch` (AD-8)

Read-only tool: it opens no transaction of its own. When the document's unverified set is not empty, it runs the close of §1.4 first, because its recompute would otherwise rebuild unverified objects with no check. A failed close returns `RECOMPUTE_ERROR`, `detail.code` `unverified.close_failed`, `detail.data.started: false`, and the sketch check does not run. Contract: `doc.recompute()` first (properties are only guaranteed fresh post-recompute; `SketchObject.execute()` runs `solve(true)` on every recompute), then `sk.solve()`, then read properties. The extra solve is necessary because `sk.DoF` returns the count of the last solve (`SketchObjectPyImp.cpp:2644`), and `recompute()` does not execute an untouched sketch opened from a file, so `DoF` reads 0 until a solve runs. FreeCAD itself solves when no recompute runs (`SketchObject.cpp:922`). `sk.solve()` writes the solved geometry and `FullyConstrained` only when it returns 0, and writes the geometry only when it differs from the stored geometry (`SketchObject.cpp:611-623`). On an already solved sketch it writes no geometry, and because no transaction is open the undo stack does not change. The `solve()` return code is never used as the DoF signal (a `0` return means "solved", not "fully constrained").

### 4.1 Report fields

| Field | Source | Notes |
| --- | --- | --- |
| `dof` | `sk.DoF` | QR-decomposition DoF count |
| `fully_constrained` | `sk.FullyConstrained` | the flag when `sk.solve()` returned 0, else `false`: FreeCAD does not update the flag after a solve that returns an error code |
| `geometry_count` / `constraint_count` | `sk.GeometryCount` / `sk.ConstraintCount` | |
| `conflicting` | `sk.ConflictingConstraints` | 1-based ids → mapped to `Constraints[id-1]` name/type |
| `redundant` / `partially_redundant` | `sk.RedundantConstraints` / `sk.PartiallyRedundantConstraints` | defensive `getattr` behind shim (1.0+ availability) |
| `malformed` | `sk.MalformedConstraints` | invalid-index / un-addable constraints |
| `evaluate_bad` (check detail) | `sk.evaluateConstraints()` | reported diagnostic; counted true only alongside non-empty `malformed`, which already fails |
| `degenerate_geometry_count` | `sk.detectDegeneratedGeometries(tol)` | zero-length/degenerate elements |
| `open_vertices` | `len(sk.OpenVertices)` | open wire endpoints |
| `under_constrained_elements` | `sk.getGeometryWithDependentParameters()` | `(geoId, posId)` list — repair-loop diagnostic |
| `solver_status_code` | `sk.solve()` | must be 0 to PASS; named in the check detail when it is not; never a DoF signal |

### 4.2 Pass/warn/fail policy (AD-8)

| Verdict | Condition |
| --- | --- |
| **PASS** | `sk.solve()` returns 0, `FullyConstrained == True` and `dof == 0`, read after `doc.recompute()` and `sk.solve()`, and no HARD FAIL condition holds |
| **HARD FAIL** | non-empty `conflicting`, `malformed` or `redundant`; `dof < 0` (over-constrained); `dof > 0` (under-constrained); `degenerate_geometry_count > 0` |
| **WARN (never fail)** | non-empty `partially_redundant` — quality warning; optional cleanup via `autoRemoveRedundants()` is a separate explicit repair action, never applied silently inside verify |

Full redundancy fails because FreeCAD fails on it. `SketchObject::execute` returns "Sketch with redundant constraints" and skips `buildShape()` (`SketchObject.cpp:301-304`), so the sketch has no rebuilt shape. `solve()` returns `-2` and does not update `FullyConstrained` (`:611-623`). Without the `solve() == 0` condition the flag would keep the value of an earlier solve, and the same constraint set would pass or fail depending on the insertion order. FreeCAD only logs partial redundancy (`:602-606`), so it stays a warning.

Constraint diagnostics in the report map 1-based solver ids to `Constraints[id-1]` names (spine error convention).

---

## 5. `verify_shape`

Deterministic read-only contract on a shape-bearing object; also the reusable gate inside `post_verify` and `is_valid_solid` (§7).

| Field | Source | Pass condition |
| --- | --- | --- |
| `is_valid` | `Shape.isValid()` | must be True |
| `check_report` | `Shape.check()` (BRepCheck) | no errors reported |
| `is_solid` / `is_watertight` | shape type is `Solid`, `Shape.isClosed()` on shells | must hold when the op claims a solid |
| `volume` / `area` | `Shape.Volume` / `Shape.Area` | volume > 0 for solids; compared to expectations where the caller supplies them |
| `bbox` | `Shape.BoundBox` (min/max, extents, center) | reported; compared when expected |
| `counts` | faces / edges / vertices / solids / shells via `countElement` | reported; compared when expected |
| `shape_tolerance` | `Shape.getTolerance(...)` | reported — downstream assertions must never be tighter (§8) |

Result is a `ValidationReport` (AD-17): every field is a re-executed deterministic check; agent claims are never echoed.

The subject is the object the caller names. With no `object`, the tool measures the document's only shape-bearing object and refuses a document that has several (`INVALID_INPUT`, `detail.code = verify_shape.object_required`), so a check never grades a sketch or a Body by accident. Each `checks` item is validated against a per-`fn` schema generated from `contracts/assertions.py` (`mcp-tools-design.md` §3.3).

---

## 6. `verify_export_*` (AD-9)

Every `export_*` completes only through its paired `verify_export_*` re-import check — "bytes were written" is never success. One tessellation source feeds both mesh formats: `MeshPart.meshFromShape(shape, LinearDeflection=lin, AngularDeflection=ang, Relative=False)` — linear **and** angular deflection (fixes the linear-only under-tessellation defect, FreeCAD #25311) — so STL and 3MF cannot silently diverge.

### 6.1 Orchestration split

Third-party oracles (trimesh, admesh, lib3mf) live only in the external MCP/harness process (AD-12). Therefore `verify_export_*` is **orchestrated on the external-process side**; the FreeCAD self-read leg runs in-FreeCAD via RPC (AD-9).

| Leg | Runs in | Checks |
| --- | --- | --- |
| STEP re-import, 3MF/STL FreeCAD self-read | FreeCAD process (via RPC, or inline headless) | fresh-document re-import; `verify_shape` on result; count/bbox comparisons |
| trimesh / admesh / lib3mf oracles | external process | file-level and mesh-level independent validation |
| Verdict assembly | external process | merges legs into one `ValidationReport`; independent-oracle disagreement = **FAIL** (disagreement is signal, never averaged) |

### 6.2 `verify_export_step` — the canonical round-trip

Export pins config **per call** through the OCC statics, never ambient defaults: `write.step.unit = MM` and `write.step.schema` set to its OCC enum name — `AP242DIS` for AP242, `AP214IS` for AP214, `AP203` for AP203. The bare name `AP242` is refused by `Part.setStaticValue` (`Failed to set 'write.step.schema'`). `TopoShape::exportStep` reads only the statics (`TopoShape.cpp:891`). The bridge does not write the user's `Mod/Part/STEP` `Scheme` preference. The statics are process-global: File > Export applies `Scheme` only when it is in `Part::supportedSTEPSchemes()` and otherwise keeps the current static (`AppImportGuiPy.cpp:579-583`), and `Import.export` never resets it. So after every `exportStep` call, success or raise, the bridge sets `write.step.schema` to what FreeCAD itself would choose: `Scheme` when it is supported (`AP203`, `AP214CD`, `AP214DIS`, `AP214IS`, `AP242DIS`), else `AP214IS`, the OCC default. Python has no getter for the schema static, so a schema a macro set directly on it is overwritten. `write.step.unit` does have a getter (`Part.exportUnits()`, `AppPartPy.cpp:2426-2446`): the bridge reads it before the pin and sets it back exactly in the same `finally`, because FreeCAD applies the `Unit` preference only at Part load (`OCAF/ImportExportSettings.cpp:133-147`) and when the STEP preferences are saved (`STEP/ImportExportSettings.cpp:99-103`), never before an export. Verify:

1. Re-import the written file into a fresh document (fresh `STEPControl_Reader` state).
2. `Shape.isValid()` + `Shape.check()` pass on the re-imported shape.
3. `Volume` within **±0.1 %** of source; `BoundBox` diagonal and `CenterOfMass` within tolerance. Several objects: the file is re-imported into a scratch document with `Import.insert` (reader options `merge`, `importHidden`, `useLinkGroup`, `mode` passed explicitly, as the writer's `exportHidden`, `legacy`, `keepPlacement`, so the operator's `Mod/Import` preferences do not change the structure), one leaf per product. The total volume, validity and counts are graded over all leaves, and each object gets `export_step.object_volume:<Name>` (±0.1 % of its own recorded volume). FreeCAD splits an object that holds several solids into one product per solid, so each object takes leaves in file order until their solid count reaches the recorded count; `export_step.objects_matched` fails when an object cannot be filled or leaves remain. A failed per-object check names the object in the verdict message. The writer is `Import.export` over scratch `Part::Feature` objects that carry each object's `Label` and a copy of its solids: the OCAF writer gives two objects that share their geometry (a simple copy, a link) one product, and the copy gives each its own, and it writes exactly the shape recorded, whatever a group holds that is hidden. `export_step.object_names` reads the product names from the written file (joining the lines OCCT wraps and decoding its quote, backslash, `\T\` and `\N\` escapes) and fails when a recorded name appears fewer times than the objects that carry it. An empty `Label` is replaced by the object `Name`. Per-object volume is the volume of the object's solids only. The root product takes the name `<document name>_export` and the file carries no colours, because the scratch features have none. A BooleanFragments object fails `export_step.topology_counts` (known defect, `deferred-work.md`).
4. Face / edge / solid counts match the source (no dropped subshapes).
5. `export_step.schema`: the first identifier of the written file's `FILE_SCHEMA` (header text before `DATA;`, may span lines) equals the schema of the recorded `ap` — `AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF` (AP242), `AUTOMOTIVE_DESIGN` (AP214), `CONFIG_CONTROL_DESIGN` (AP203). The check reads the file, never a setting. No `FILE_SCHEMA` fails the check with `measured: null`.

### 6.3 `verify_export_stl` — dual independent mesh oracles

- **trimesh (primary):** `is_watertight`, `is_winding_consistent`, `is_volume`, `mesh.volume` within the deflection-derived band (§8 — never ±0.1 %), and an **even** `euler_number`. A closed orientable surface has even Euler characteristic (Σ 2−2g over its bodies), so an odd value signals a non-closed/non-manifold mesh; a *specific* genus is NOT required — a through-hole part (χ=0) and a multi-body compound (χ=4) are valid exports, and flipped-normals detection comes from `is_volume`, not Euler.
- **Second oracle:** admesh where available (check-only mode: unconnected facets, bad normals, degenerate facets, holes; auto-repair is a separate remediation tool, never silently applied inside a pass). admesh is dormant upstream and Linux-leaning; the fallback second oracle is chosen at the Phase 0 gate (AD-9). The verifier interface takes an abstract `SecondStlOracle` so the pin is a config swap.
- trimesh/second-oracle disagreement → FAIL.
- Several objects are one merged mesh: only the total volume is graded (per-object volume is not recoverable from a merged mesh). The writer records the facet count of each object; trimesh and the second oracle weld vertices and grade soundness inside one object at a time, because two objects that touch share vertex positions and welding across them reads as a non-manifold edge. Counts that do not add up to the written facets are ignored and the whole mesh is graded as one.

### 6.4 `verify_export_3mf` — layered oracle stack

1. **lib3mf (container/spec layer):** parses clean; declared `unit == "millimeter"` and the source document was mm (guard against the writer's hardcoded-mm unit lie); object `type` consistent with actual manifoldness (catches non-watertight mesh labelled `type="model"`); required metadata present.
2. **trimesh (geometry layer):** same assertions as STL.
3. **FreeCAD self-read (in-FreeCAD via RPC):** re-import; facet/vertex counts and bbox match — necessary but not sufficient (FreeCAD's lenient reader accepts its own writer's defects).
4. Exported object/facet count matches the intended object set (guards visibility-filtered partial export, FreeCAD #22483). Several objects: each object is its own mesh object of the file. FreeCAD's writer drops object names (`Exporter3MF::addMesh` ignores `name`), so after `Mesh.export` the bridge adds `name="<Label>"` to each `<object>` of `3D/3dmodel.model` and copies every other archive part unchanged except `[Content_Types].xml`: the GUI writer adds one thumbnail per mesh and one `Default Extension="png"` entry per thumbnail, and lib3mf refuses a repeated content type, so the entries are reduced to one per extension. A name has each control character (tab and newline included) replaced by a space, because lib3mf refuses every numeric character reference. lib3mf checks `lib3mf.object_count`, `lib3mf.object_names` (read from the file) and trimesh checks `trimesh_3mf.object_volume:<Name>` per object within that object's deflection band; the trimesh geometry layer covers all meshes together against the total. A one-object 3MF is written unnamed and keeps its checks.
5. Slicer-acceptance smoke test and lib3mf-as-fallback-writer: deferred to the Phase 4 realism gate (spine Deferred table).

Any layer failing, or any cross-oracle disagreement → FAIL.

---

## 7. Assertion Primitive Vocabulary (Phase 3, AD-13)

Fixed, closed vocabulary in `contracts/` (names + signatures); measurement implementations in `usecases/`, wrapping the `Face.Surface` typed-geometry path (`Part.Cylinder.Radius/.Center/.Axis`) that the shipped Measure module already uses — wrapped, not forked. Assertions measure **geometry in an explicit anchor frame**; feature metadata (e.g. `PartDesign::Hole.Diameter`) is diagnostic hint only; sub-element index selectors are banned in specs (AD-13). Each primitive returns `(passed, measured, expected, tolerance, detail)` inside a `ValidationReport`.

### 7.1 Frame and selectors

- `anchor_frame(spec) -> Frame` — declared per spec as `{kind, ref}` from the closed derivation set: **named datum | base sketch plane | largest planar face fallback**, resolved by one shared implementation (`usecases/assertions.py`). All subsequent measurements are transformed into this frame before comparison. The shape is measured in document coordinates (a feature in a moved Body is placed by its global placement).
  - `named_datum` / `base_sketch_plane`: `ref` names an object by `Name`, else by a `Label` exactly one object carries; the frame is that object's global placement.
  - `largest_planar_face` (`ref: null`): the planar face of largest area; ties go to the lowest centroid Z, then the lowest mapped element name, then (without mapped names) the lowest centroid X, then Y. A tie that survives every rule leaves the frame unresolved. Origin at the face centroid, +Z from the face into the part, in-plane X = document X projected onto the face (document Y when the face is normal to X). In-plane positions therefore follow document X, not the part: a spec in this frame asserts positions on the centroid axis, where an in-plane rotation does not move them.
  - The report banner records the resolved frame: kind, ref, the entity it came from (object `Name`, or the face's mapped name), origin and axes.
  - A frame that does not resolve (ref absent or ambiguous, no planar face, surviving tie) fails only the frame-dependent checks, each with `detail.code = invalid_input.unsupported_assertion`; volume, validity and other frame-free checks are still measured.
- A selector that matches nothing fails its check the same way (`invalid_input.unsupported_assertion`), never a pass and never a skip.
- `HoleSelector` — a geometric query (radius band, axis direction relative to frame, position region), never an index. Resolution at assert-time yields logical holes after disambiguation (§7.3).

### 7.2 Primitive set

| Primitive | Signature | Measurement |
| --- | --- | --- |
| `is_valid_solid` | `(shape)` | `verify_shape` gate (§5) |
| `count_cylindrical_holes` | `(shape, frame, radius, axis_dir, tol) -> int` | filter cylindrical `Face.Surface`, disambiguate (§7.3), group coaxial, count logical holes |
| `hole_diameter` | `(shape, selector, expected, tol)` | `2 * Part.Cylinder.Radius` |
| `hole_position` | `(shape, selector, expected_xy, tol)` | cylinder axis intersected with / `.Center` projected onto the anchor plane, in frame coords |
| `hole_spacing` | `(shape, sel_a, sel_b, expected, tol)` | axis-to-axis distance (projected centers in frame; `distToShape` witness as cross-check) |
| `hole_through` | `(shape, selector)` | axis exits both sides: `section()` at entry and exit faces both open, or axial extent (`Face.ParameterRange`) spans local thickness |
| `distance_between` | `(shape, sel_a, sel_b, expected, tol)` | `Shape.distToShape` min distance |
| `angle_between` | `(shape, sel_a, sel_b, expected, tol)` | face normals (`normalAt`) / edge directions; includes perpendicular/parallel as expected = 90°/0° |
| `expect_bbox` | `(shape, frame, x, y, z, tol)` | exact extents (`optimalBoundingBox`) measured in the anchor frame (never the naive global bbox on non-axis-aligned parts), compared sorted: the order of `x, y, z` is ignored |
| `expect_extent` | `(shape, frame, direction, length, tol)` | oriented extent along a frame direction |
| `expect_volume` | `(shape, expected, rel_tol)` | `Shape.Volume` |

Every Phase 3 spec compiles to a set of these; whole-shape similarity (Chamfer/IoU) is never a primary metric (AD-13).

### 7.3 Disambiguation rules (normative for `count_cylindrical_holes` and selectors)

1. **Hole vs boss:** a cylindrical face is a hole wall iff material lies *outside* the cylinder — test the face orientation/normal (hole wall normal points toward the axis) or an inside-solid membership test on a point offset from the wall toward the axis.
2. **Coaxial grouping:** cylindrical faces sharing an axis direction and collinear centers (within angular/positional tolerance) merge into **one logical hole** before counting (stepped walls / split faces).
3. **Fillet filtering:** exclude cylindrical faces that are partial arcs — count only faces whose bounding edges include full circles; additionally filter by the spec's radius band (fillets are typically small-radius partial cylinders).
4. **Countersink/counterbore:** a cone (or larger coaxial cylinder) sharing the hole axis is recognized as part of the same logical hole; its diameter/angle is checked only when the spec asserts it.
5. **Metadata cross-check (diagnostic only):** when a `PartDesign::Hole` feature exists, declared-vs-measured mismatch is reported as an explanatory detail, never as the verdict.

---

## 7a. Visual Verification Leg (AD-21)

Dual-channel done: a generated part is done ⇔ geometry assertions (§7) PASS **∧** the visual review passes. Conjunctive only — a visual pass can never carry a part whose geometry failed, and per-operation verification (§1) stays geometry-only. **This repository produces the images and the checklist; the driving agent performs the review** (AD-35). No judge client, no model call, and no verdict-producing code lives in the source tree.

- **Reviewer:** the driving agent, following the `visual-review` skill. Independence between actor and reviewer is deliberately traded away for keeping judgement out of the code — the agent that built the part is the agent that looks at it. What replaces it is the AD-13 citation boundary: the agent's read steers its next action but never becomes a cited number.
- **Inputs (standard visual set, assembled once at part-done):**
  1. **3D iso render** (constructed-scene renderer) — gestalt, feature presence, orientation.
  2. **Focus views** — one per spec-named feature (`view.focus` selectors).
  3. **Dimensioned TechDraw projections, front/top/right** — auto-generated per-axis 2D engineering drawings [user decision, full-dims-at-Phase-3]. Line art gives perspective-free proportions/symmetry/layout; the dimension callouts cross-check stated dimensions against the spec text — the only check that can catch spec→assertion mistranslation.
  4. The spec text + a structured checklist derived from it ("flange present and perpendicular", "two holes 40 mm apart per drawing callout", "proportions consistent with 60×40×5").
- **Drawing generation:** runs on a **TempDoc copy** (AD-20 reserved prefix — TechDraw page objects never pollute the part document): `TechDraw::DrawPage` + three `DrawViewPart` projections + dimensions generated **from the part's named driving parameters and the spec's assertion set** (dimension what the spec states — design-intent principle; parameter-sourced, not view-geometry-picked, so TNP-immune). Export page to PNG/SVG, discard TempDoc. Drawing images are written at legible resolution (≥2048 px page width — review images are artifacts the agent reads rather than payloads travelling through client context, so the AD-10 *user-facing* render budget does not govern them; the ≥2048 px floor is fixed in AD-21).
- **Precedence on dimensions:** a drawing-callout-vs-spec mismatch the agent notices is a **finding that blocks done** and triggers investigation of both the part and the assertion compilation; geometry assertions (§7) remain the authoritative measurement — a visual read never overrides a passing geometric measurement with a misread callout, so findings are re-checked against `verify_*` measurements before rework.
- **Entry-gate additions:** headless drawing-export spike (GUI-module dependency risk — verify SVG/PNG export under the render-leg environment); drawing-generator fault cases, where a planted wrong-callout drawing must be caught by an operator or agent reading it.
- **Output:** the agent writes its per-part findings — view, observation, severity — into the AD-17 run workdir alongside the geometry discrepancy vector, and repairs from both.
- **Degradation:** render capability `none` or the drawing unavailable → the visual set cannot be assembled and the part is **not done**; an incomplete set is never reviewed, because a verdict read from a partial set would be reported with the same confidence as one read from the full set.
- **Enforcement is an evidence trail, not a runtime check.** A run whose workdir carries no visual evidence is an incomplete run, caught by AD-19's ≥20 % human spot-audit. Absence of evidence is detectable by a human reading the workdir and by nothing at runtime — the accepted cost of keeping judgement out of the code.

## 8. Tolerance Policy

Defaults below are starting points; **exact values are calibrated by each phase's ≥10-case fault-injection suite** (AD-19, spine Deferred) until every validator reports sensitivity ≥ 95 % and false-alarm ≤ 5 % (AD-13) — tolerances are tuned against planted faults, not guessed. No assertion may be tighter than the shape's own `Shape.getTolerance` (spine convention).

| Quantity | Default tolerance | Notes |
| --- | --- | --- |
| Fingerprint mass-prop quantization | 1e-6 (absolute, per component) for volume, area, bbox, COM; principal moments and inertia tensor: per object `10^(floor(log10(s) + 1e-9) − 9)`, `s` = largest absolute diagonal component of the tensor, 1e-6 when `s` is 0 or not finite | AD-6 fixed. The exponent 9 was calibrated on a copy of `kiwibox-drawer.FCStd`: abort + recompute moves the tensor and its eigenvalues by up to 1.1e-15 of `s`, 1.8e-6 of the step. Recalibrate the exponent after a FreeCAD or OCCT version change: the integration's jitter belongs to the kernel build. A fixed absolute step for the tensor is rejected: it hides the rotation of a small part |
| Fingerprint digest | exact equality | same serializer tag only |
| Linear dimension (diameter, spacing, position, extent) | ±0.05 mm absolute, plus relative band for large dims | per-assertion override allowed in spec |
| Angle (perpendicularity, `angle_between`) | ±0.1° | via normal dot-product |
| STEP round-trip volume | ±0.1 % | AD-9 fixed |
| STEP bbox diagonal / CoM | ±0.1 % / ±0.05 mm | calibrate |
| Mesh (STL/3MF) volume band | `(2/3) · linear_deflection · surface_area` (chordal-sag bound), **never ±0.1 %** and never bbox-relative | AD-9 fixed rule; chordal facets sit ≤ `linear` below a curved surface (avg sag `(2/3)·linear`), so the volume deficit is bounded by that × area — a bbox-relative band under-bounds doubly-curved surfaces (spheres) ~3× |
| Mesh counts (self-read leg) | exact match on facet/vertex counts vs written mesh | same tessellation source |
| Coaxial grouping | axis angle ≤ 0.1°, center-line offset ≤ 0.01 mm | calibrate |
| Degenerate sketch geometry | `detectDegeneratedGeometries` default tol | kernel default; calibrate |
| Volume assertion (`expect_volume`) | ±1 % relative | magnitude sanity, not precision |
| Floor for all of the above | `Shape.getTolerance` of the measured shape | never assert tighter than the B-rep's own tolerance |
| Verdict comparison and output rounding | Verdicts compare the once-rounded deviation against the raw band: `displayed_deviation` takes the absolute difference of the raw measured and expected values and rounds it once at display precision. Tool output rounds every float to FreeCAD's `Decimals` unit preference (default 2), read on each call. The addon preference `RoundToDisplay` (default on) turns both off: output stays raw and verdicts compare the raw deviation | Applies to assertions and to STEP/STL/3MF export checks. Solver and kernel noise below the display step cannot change a verdict, and a verdict cannot contradict its displayed numbers. The operands are never rounded separately and the band is never rounded. Echoed tolerances stay raw. The fingerprint keeps its 1e-6 quantum |

---

## 9. Verification Obligations on This Subsystem (AD-13 / AD-19)

The validators themselves are validated before their scores are citable:

- **Fingerprint:** planted 1 µm dimension change / hole add-delete / mirror must change the digest; N repeated hashes of an unchanged document in one process must be identical; BRep-hash and mass-prop oracles must agree on the benchmark.
- **Rollback:** deliberately reproduce the #6031 pattern (sketch-on-plane) and confirm the hash-mismatch path fires and the snapshot restore re-verifies.
- **TNP guard:** the two known false-negative traps — dressup silent edge drop, coincidental witness match — are planted cases; the 5 TNP-provoking benchmark scenarios must all be flagged.
- **Sketch:** planted unconstrained line, duplicate dimension, over-definition, bad-index constraint, zero-length edge — each maps to a distinct property signal.
- **Export:** planted dropped solid, unit lie, hole in mesh, flipped normals, non-manifold edge, `type="model"` on open surface, corrupt container.
- **Assertions:** planted missing hole, wrong diameter, mirrored pattern, 0.5 mm spacing error.
- **Robot-description export (Phase 5, AD-22):** planted wrong-frame axis, cyclic kinematic tree, second root, negative/implausible inertia, unresolved mesh, mm-as-m unit lie — each must be caught by the `verify_export_urdf`/`verify_export_sdf` re-parse leg — the full ≥10-case list (AD-13 floor) is in robot-description-and-sourcing-design.md §7; the six named here are illustrative, not the suite (schema + single-root-acyclic tree + normalized joint axes + positive inertials + mesh-resolve). Designed and fault-tested at the G5-robot entry gate.

Each suite must show sensitivity ≥ 95 % / false-alarm ≤ 5 % before phase implementation begins (AD-19); reports carry the spine banner (FreeCAD version, `ElementMapVersion`, validator sensitivity).
