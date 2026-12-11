# Red team 14.10b

Diff `b7637ab1...2e0064a0`. Export by `git archive 2e0064a0`. Host only: no FreeCAD, no container, no Docker.
Method: `bmad-code-review` adversarial lens; every claim below has a run, or sits under "Not reproduced".

## Summary

- Early-stop proof (c): no false proof found. A random harness ran 20,000 documents and 40,000 proofs. The new `_prove_rollback` gives the same verdict and the same after-digest as the base logic every time. An early stop never writes the cache.
- Wrapper (d): no host-reproducible defect. Risks that need FreeCAD are listed under "Not reproduced".
- Two lows reproduced: a spec "Never" rule broken by the commit, and a cost claim that the builder's own A/B data does not support.

## Reproduced

### RT-1 — low — spec Never-rule breach: CAP-7 build scripts are committed

- Where: `tests/uat/run/2026-12-11-s14-10b-cap7/build_cap7_copy.py`, `tests/uat/run/2026-12-11-s14-10b-cap7/build_in_gui.py`.
- Rule: `spec-14-10b-failure-path-cap7-cache.md:26`: "the CAP-7 build script stays uncommitted under `tests/uat/run/2026-12-11-s14-10b-*/`". Decision 53 does not change this rule. The lead's brief also says "timing scripts, uncommitted".
- Reproduction:
  ```
  $ git log --oneline b7637ab1..bb8212d0 -- tests/uat/run/2026-12-11-s14-10b-cap7/build_cap7_copy.py tests/uat/run/2026-12-11-s14-10b-cap7/build_in_gui.py
  2e0064a0 docs(14-10b): record the failure-path, CAP-7 and D2 build with its evidence
  $ git ls-tree -r 2e0064a0 --name-only tests/uat/run/2026-12-11-s14-10b-cap7/ | grep '\.py$'
  tests/uat/run/2026-12-11-s14-10b-cap7/build_cap7_copy.py
  tests/uat/run/2026-12-11-s14-10b-cap7/build_in_gui.py
  tests/uat/run/2026-12-11-s14-10b-cap7/time_cap7.py
  ```
- No FCStd is committed (`.gitignore` has `*.FCStd`). The scripts hold no private model data, only object names and `/tmp` paths.
- Fix: remove the two build scripts (and `time_cap7.py`, if "timing scripts, uncommitted" applies) from the commit, or record a decision that allows them.

### RT-2 — low — cost claim "about 5 % / +1.3 s" is below the builder's own A/B data

- Where: `src/freecad_buddy/usecases/fingerprint.py:137-138` (comment: "1.3 s over a fresh fingerprint of the reference copy (about 5 % of computing those entries)"); `build-14-10b.md` section (d); decision 53 ("about +1.3 s on a full fresh pass").
- The committed samples show a rise 1.3x to 3.4x larger than the stated compound cost, in two separate A/B sets:
  ```
  $ python3 -I -c '<medians over ab-phases.md and overhead/fp-after.log samples>'
  proof fp2 median base 35.69 new 40.06 delta +4.38 s (+12.3%)
  success fp_after median base 15.96 new 17.71 delta +1.75 s (+11.0%)
  pairs new>base success: 14/16
  stated compound cost, all 89 objects: 1.32 s
  ```
  Samples: `tests/uat/run/2026-12-11-s14-10b-c/ab-phases.md` (proof fingerprint 2: base 37.40, 33.97; new 39.51, 40.62), `tests/uat/run/2026-12-11-s14-10b-overhead/fp-after.log` (base 16.289, 15.425, 15.631, 17.890; new 16.552, 18.571, 18.525, 16.895).
- The success-path pass computes only the rebuilt objects, but it rose more (+1.75 s) than the compound cost of all 89 objects (1.32 s). The builder calls the rest "noise". n = 2 and n = 4 at load average about 10 cannot separate noise from cost. A likely mechanism: the first compound on a fresh shape costs more (`d2_compound_repeat.log`: `print_sensor_option1` first 123.9 ms, repeat 34.0 ms), and proof fingerprint 2 runs on a freshly reopened document.
- Impact: the cost comment and decision 53 may understate the success-path rise (about 11 % on a fuse rebuild, not about 5 %). Not a correctness defect.
- Fix: state the measured range (+1.3 s isolated, +1.75 s to +4.4 s in A/B at load about 10), or measure again at low load with n of 8 or more.

### Attacks that failed (reproduced as negative results)

1. **False proof from the early stop — none.** Harness below (`rt_early_stop.py`), 20,000 random documents. Each has plain, null, no-`Shape`, datum, link and null-link objects. The "after" document has random deletes, adds, geometry changes, bytes-only changes, null changes and a shuffled object order. For each case it checks:
   - when `fingerprint(after, fresh=True, expected=fp_before)` is `None`, then the full record is not `fingerprints_equal` and not `massprops_equal` to `fp_before` (no stop on an equal document);
   - when it is not `None`, it equals the plain fresh record (no partial record);
   - on `None`, `_ENTRY_CACHE[doc.Name]` is the same object with the same content (no cache write);
   - the new `transaction._prove_rollback` and the base logic (from `b7637ab1`) give the same proof path and after-digest, for `undo_enabled` True and False, with a random restored document.
   ```
   $ PYTHONPATH=<export>/src uv run --project <repo> --no-sync python rt_early_stop.py
   20000 trials OK {'none': 9251, 'full': 10749, 'verified': 16840, 'snapshot': 15831, 'not_proven': 7329}
   ```
   Harness can fail: with the mutant `fp._differs = lambda entry, expected_entries: True` it stops at once with `AssertionError: (0, 'stop although digest equal')`.
   Reason it holds: `_differs` uses the same `massprops_changed` as `massprops_equal`; the digest covers the full `massprops`. So an invariant difference implies both proofs fail, and `None` only sends the call to the snapshot restore, which runs every check as before.
2. **Entry missing on one side, different count, non-shape state.** Covered by the harness (adds, deletes, `noshape`). An object that `fp_before` holds and the document lacks is not seen by the early stop, but the full compare still fails; verdict equal. `state_probe` is skipped only when the record is `None`, which goes to the restore, where `state_restored(restored)` still runs (`transaction.py:574`).
3. **Stale or partial cache.** `_entries` builds `current` locally; `_ENTRY_CACHE[doc.Name] = current` runs only after `_entries` returns (`fingerprint.py:652`). After an early stop the cache keeps the entries from `fp_before`. They still validate by `isEqual` (plain) or by key (link), so no stale read. The old in-place pass left entries under the closed document's `Name` too; no regression.
4. **Host suite and static checks on the export.**
   ```
   $ pytest -q tests/external --deselect tests/external/test_fcb_cua_wrapper.py --deselect tests/external/test_fcb_py_wrapper.py
   2497 passed, 6 skipped, 33 deselected, 7 warnings in 124.22s
   $ python scripts/check_imports.py      -> check_imports OK, rc=0
   $ ruff check <5 changed .py files>     -> All checks passed!
   ```
5. **Patched `fingerprint` fakes.** `test_mutation_protocol.py:276` takes `**options`. No plant forces a comparison to `True`, so no test can now pass because the early stop skips a plant.

## Not reproduced (FreeCAD-only; infc test to add)

- **NR-1 — low — the wrapper changes saved bytes.** `Part.Compound([shape])` (`fingerprint.py:140`) clears the top TShape `Free` flag on the live shape. `BRepTools` writes that flag, so a `.brp` saved after a fingerprint can differ from one saved before (flag line `1100000` -> `0100000`, per `probe/d2_cause.log`). `SavedShapeTest` checks geometry, element maps, `State` and `UndoCount`, not the saved bytes. Decision 53 accepts the flag change. Test to add: save an unlinked `Part::Box` with `saveCopy` before and after `fingerprint(doc, fresh=True)`, unzip both FCStd files, diff the `PartShape*.brp` members, and assert that only the `Free` flag of the top TShape differs.
- **NR-2 — low — an exception inside `Part.Compound` is not caught in C++.** `TopoShapeCompoundPy::PyInit` calls `makeElementCompound` outside its `try` (`docs/references/FreeCAD/src/Mod/Part/App/TopoShapeCompoundPyImp.cpp:95`), and `PyObjectBase::__PyInit` has no catch (`src/Base/PyObjectBase.h:272`). A C++ exception from `mapSubElement` would escape into CPython and can end FreeCAD. Source today has no throw on that path (the hasher throw is commented out, `TopoShapeExpansion.cpp:914`), so the risk is low. Test to add: fingerprint a shape with a mismatched `Hasher` (a shape copied from another document) and a compound of compounds; assert no exception and the same digest on two fresh passes.
- **NR-3 — low — a frozen top TShape changes in-place edits.** After a fingerprint, an in-place `Shell.add` or `Face.addWire` on `obj.Shape` raises `TopoDS_Builder::Add`. The build record and decision 53 accept this. Test to add: `Part::Feature` with a compound `Shape`; call `obj.Shape.add(...)` from a script before and after a fingerprint, and record the behaviour in a test so a later change is seen.
- **NR-4 — low — first-call compound cost on reopened shapes.** See RT-2. Test to add: time `Part.Compound([shape])` on the 90k-face object just after `openDocument` and again on the second call, in `fcb-desktop`.
- **NR-5 — low — latent test fragility.** `tests/infc/test_confirm_gate.py:587` and `:617` define `counting(document, fresh=False)` with no `**options`. If one of those gated calls ever failed into `_prove_rollback`, the call `fingerprint(..., expected=fp_before)` would raise `TypeError` in the fake. No current test reaches that path.
- **NR-6 — low — plant semantics moved.** `tests/infc/rollback_plant.py` `abort_proof_mismatch` makes the first `fingerprints_equal` / `massprops_equal` call return `False`. If the in-place pass stops early, that first call is now the restore proof's, so the plant would cause `RollbackNotProven` instead of a forced in-place mismatch. All current users have an abort that restores, so the in-place pass completes. No false pass found.

## Verdict

**PASS.** No high and no medium finding. Two lows reproduced (RT-1 commit scope, RT-2 cost claim). Six FreeCAD-only lows are not reproduced.

## Appendix: harness `rt_early_stop.py`

Ran from the scratchpad with `PYTHONPATH=<export>/src`; deleted after the run.

```python
"""Red-team property check: fingerprint(expected=) early stop vs the full proof (host fakes)."""
import copy
import random
import sys
import types

sys.modules["Part"] = types.SimpleNamespace(Compound=lambda shapes: None)

from freecad_buddy.contracts import fingerprints_equal, massprops_equal  # noqa: E402
from freecad_buddy.usecases import fingerprint as fp  # noqa: E402
from freecad_buddy.usecases import shim, transaction  # noqa: E402

shim.export_binary_available = lambda: False
shim.serializer_tag = lambda: "exportBrep"


class Shape:
    def __init__(self, vol, raw, null=False):
        self.vol, self.raw, self.null = vol, raw, null

    def isNull(self):
        return self.null

    def isEqual(self, other):
        return other is self

    def exportBrep(self, buffer):
        buffer.write(self.raw)


def massprops(shape):
    return {"volume": float(shape.vol), "area": 0.0, "bbox": [0.0] * 6, "com": [0.0] * 3,
            "principal_moments": [0.0] * 3, "inertia": [0.0] * 6, "quantum": fp.Q}


fp._massprops = massprops


class Doc:
    def __init__(self, name, objects):
        self.Name, self.Objects = name, objects


class Obj:
    def __init__(self, name, type_id="Part::Feature", shape="absent", linked=None):
        self.Name, self.TypeId = name, type_id
        if shape != "absent":
            self.Shape = shape
        if linked is not None:
            self.LinkedObject = linked


def random_doc(rng, name="D"):
    doc = Doc(name, [])
    for index in range(rng.randint(0, 6)):
        kind = rng.choice(["plain", "plain", "null", "noshape", "datum", "link", "linknull"])
        oname = f"O{index}"
        if kind == "plain":
            obj = Obj(oname, shape=Shape(rng.randint(1, 3), bytes([rng.randint(1, 3)])))
        elif kind == "null":
            obj = Obj(oname, shape=Shape(0, b"", null=True))
        elif kind == "noshape":
            obj = Obj(oname)
        elif kind == "datum":
            obj = Obj(oname, "App::Plane", shape=Shape(9, b"\x09"))
        elif kind == "link":
            obj = Obj(oname, "App::Link", shape=Shape(rng.randint(1, 3), bytes([rng.randint(1, 3)])))
        else:
            obj = Obj(oname, "App::Link", shape=Shape(0, b"", null=True))
        doc.Objects.append(obj)
    return doc


def mutate(rng, doc):
    out = Doc(doc.Name, [])
    for obj in doc.Objects:
        roll = rng.random()
        if roll < 0.1:
            continue  # deleted
        new = copy.copy(obj)
        if hasattr(obj, "Shape") and roll < 0.3:
            new.Shape = Shape(rng.randint(1, 3), obj.Shape.raw)  # geometry change
        elif hasattr(obj, "Shape") and roll < 0.45:
            new.Shape = Shape(obj.Shape.vol, bytes([rng.randint(1, 3)]), obj.Shape.null)  # bytes only
        elif hasattr(obj, "Shape") and roll < 0.5:
            new.Shape = Shape(0, b"", null=True)
        out.Objects.append(new)
    if rng.random() < 0.2:
        out.Objects.append(Obj("Z9", shape=Shape(1, b"\x01")))
    rng.shuffle(out.Objects)
    return out


def old_prove(document, fp_before, undo_enabled, restored):
    record = fp.fingerprint(document, fresh=True)
    if fingerprints_equal(record, fp_before) or (undo_enabled and massprops_equal(record, fp_before)):
        return "rolled_back_verified", record["digest"]
    record = fp.fingerprint(restored, fresh=True)
    if not massprops_equal(record, fp_before):
        return "not_proven", record["digest"]
    return "rolled_back_via_snapshot", record["digest"]


def new_prove(document, fp_before, undo_enabled, restored):
    transaction._restore_from_snapshot = lambda _d, _p: restored
    try:
        _, proof, record = transaction._prove_rollback(document, fp_before, "x", undo_enabled, recompute=False)
    except transaction.RollbackNotProven:
        return "not_proven", fp.fingerprint(restored, fresh=True)["digest"]
    return proof, record["digest"]


rng = random.Random(1410)
counts = {"none": 0, "full": 0, "verified": 0, "snapshot": 0, "not_proven": 0}
for trial in range(20000):
    before_doc = random_doc(rng)
    fp._ENTRY_CACHE.clear()
    expected = fp.fingerprint(before_doc)
    after_doc = mutate(rng, before_doc)
    cache_snapshot = copy.copy(fp._ENTRY_CACHE.get("D"))
    cache_object = fp._ENTRY_CACHE.get("D")
    stopped = fp.fingerprint(after_doc, fresh=True, expected=expected)
    if stopped is None:
        counts["none"] += 1
        assert fp._ENTRY_CACHE.get("D") is cache_object, "cache replaced on early stop"
        assert fp._ENTRY_CACHE.get("D") == cache_snapshot, "cache content changed on early stop"
    plain = fp.fingerprint(after_doc, fresh=True)
    if stopped is None:
        assert not fingerprints_equal(plain, expected), (trial, "stop although digest equal")
        assert not massprops_equal(plain, expected), (trial, "stop although massprops equal")
    else:
        counts["full"] += 1
        assert stopped == plain, (trial, "partial or different record")
    restored = mutate(rng, before_doc) if rng.random() < 0.5 else before_doc
    for undo in (True, False):
        fp._ENTRY_CACHE.clear()
        old = old_prove(after_doc, expected, undo, restored)
        fp._ENTRY_CACHE.clear()
        new = new_prove(after_doc, expected, undo, restored)
        assert old == new, (trial, undo, old, new)
        counts[{"rolled_back_verified": "verified", "rolled_back_via_snapshot": "snapshot"}.get(new[0], new[0])] += 1
print("20000 trials OK", counts)
```
