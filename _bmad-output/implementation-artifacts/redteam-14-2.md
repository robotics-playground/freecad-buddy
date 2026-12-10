# Story 14.2: red team

Target: `37f81816...1f21c248` (branch `feat/gui-responsiveness-14-2`), round-2 batch `69ae1440..7897809a` first.
Quality bar: `quality-bar-14-2.md`. Known findings (build report rounds 1 and 2) not re-reported.
Method: `bmad-code-review` lenses (blind, edge, gap) run by one red-team agent, on an export of `1f21c248`
and of `37f81816` for the regression check. FreeCAD did not run on the host. No Docker.

## Reproduced

### RT-1 — high — Q1, Q4 (AD-6 key, AD-5 proof) — stale link entry: digest says "unchanged" when geometry moved

`src/freecad_buddy/usecases/fingerprint.py:482-484`:

```python
for name in sorted(member.PropertiesList):
    if "Output" in member.getPropertyStatus(name):
        continue
```

FreeCAD 26.3 (the `fcb-desktop` version) registers `Part::LinkArray`, `LinkArrayLinear`, `LinkArrayPolar`,
`LinkArrayCircular`, `LinkArrayPath`, `LinkArrayPoint` (`src/Mod/Part/App/AppPart.cpp:467-472` at tag `26.3`).
Each one is an `App::Link` subclass: it has the link extension and no `Shape` property, so `_is_link` is true.
`LinkArray::enforceLinkArrayPropertyStatus` (26.3 `LinkArray.cpp:218-233`) sets the dynamic `Output` status on
the properties that carry the array geometry:

```cpp
ElementCount.setStatus(App::Property::Output, true);
PlacementList.setStatus(App::Property::Output, true);
ScaleList.setStatus(App::Property::Output, true);
ElementList.setStatus(App::Property::Output, true);
```

`getPropertyStatus` returns a dynamic `Output` bit as the string `"Output"` (26.3 `PropertyContainerPyImp.cpp:227`,
`statusMap["Output"]`), so the key skips all four. With `ShowElement = False`, the link shape is the base shape moved
by each `PlacementList` entry (`PartFeature.cpp` `_getTopoShape`, array branch). `execute()` writes `PlacementList`
from an object that is not the linked object: the `Path` of `LinkArrayPath`, the `Axis` of `LinkArrayPolar`
(`PropertyLinkSub`, scope Global). The key holds only the name of that object. So:

- edit the path sketch, or turn a datum axis, then recompute: `PlacementList` changes, the key does not, and the
  cache serves the old entry.
- a datum axis is skipped by the fingerprint (`_is_datum`), so the whole digest stays equal.
- `transaction.py:706` takes `fp_before` from the link cache. `_prove_rollback` (`transaction.py:410-414`) compares a
  fresh record with that stale baseline, so it can prove a rollback to the wrong state. Build-report finding 13
  ("`fp_before` is built with the link cache") was accepted because "the key is sound". This finding shows that the
  key is not sound.
- the cache key is the document `Name` (`fingerprint.py:527`), and the cache stays after a document closes. A different
  document with the same `Name` and the same array inputs gets the stale entry too.

Reproduction: fakes that copy the 26.3 rules above. `getPropertyStatus` returns `"Output"` for the four properties.
The link `.Shape` is built anew from `PlacementList` on every read. A datum has `TypeId` `App::Line`. Scripts were run
with the repo `.venv` python against `git archive 1f21c248 src` and `git archive 37f81816 src`. The core script (`rt1b`):

```python
doc = FakeDoc("RT1b"); box = doc.add(Plain("Box", "box 10x10x10 at x=50"))
axis = doc.add(Datum("DatumLine", "axis +Z"))
polar = doc.add(FakeLink("Polar", box, {"Axis": ("DatumLine", ()), "Count": 4, "ShowElement": False,
    "PlacementList": ["rotZ 0", "rotZ 90", "rotZ 180", "rotZ 270"], "ElementCount": 4, ...}, STATUS, array_shape))
before = fp.fingerprint(doc)
axis.Shape = FakeShape("axis +X"); polar.props["PlacementList"] = ["rotX 0", ...]   # turn axis + recompute
cached = fp.fingerprint(doc); fresh = fp.fingerprint(doc, fresh=True)
```

Output:

| Script | Head `1f21c248` | Base `37f81816` |
| --- | --- | --- |
| `rt1` LinkArrayPath, path sketch edited | `PathArray` entry cached `5d782c8b0c4b` = before, fresh `9d66380f8255`; `changed` (cached) `['Sketch']`, fresh `['PathArray', 'Sketch']` → `STALE HIT` | `no stale hit` |
| `rt1b` LinkArrayPolar on datum axis | digest before `d7dd8ab46156`, cached `d7dd8ab46156`, fresh `f3de0bb157c6` → `STALE DIGEST: cached says unchanged` | cached = fresh `1571f6d2ba51` → `no stale digest` |
| `rt1c` `_prove_rollback` with cached `fp_before`; pre-op state `rotX`, abort leaves `rotZ` | `proof: rolled_back_verified` (wrong state proven) | first check fails, goes to snapshot restore (correct path) |

(Run with the final fake. In it the centre of mass depends on the geometry bytes. The digests in the `rt1b` row are from
the first run; the second run gave head before = cached `b621685906d1`, fresh `1571f6d2ba51`. The verdict is the same.)

Regression: the story added it. At base, every link went through `isEqual`, which never matches a link shape that is built anew.

Fix direction (for the builder):
- Do not skip `Output` properties in `_link_key`. Exclude only `Label2` and `Visibility` by name.
- Or key only `App::Link` and `App::LinkElement` by `TypeId`, and compute every other link-extension type anew.

Add the infc test in Not reproduced, NR-1.

## Not reproduced

| Id | Claim | Severity | infc test to add |
| --- | --- | --- | --- |
| NR-1 | RT-1 in real FreeCAD 26.3 (the host proof uses fakes) | high if it holds (expected) | `Part::LinkArrayPolar` on a box. `Axis` = an `App::Line` datum. `ShowElement = False`, `Count = 4`. Recompute and call `fingerprint(doc)`. Turn the datum placement 90° and recompute. Assert `fingerprint(doc)["digest"] == fingerprint(doc, fresh=True)["digest"]`. Do the same for `Part::LinkArrayPath` with a sketch path whose line gets longer. Add a two-pass `LinkArrayLinear` case: set `Interval`, fingerprint with no recompute, recompute, fingerprint, and compare with fresh. |
| NR-2 | An `App::Link` whose `ElementList` holds another link array (not a `LinkElement`). The key reads `usable[element.LinkedObject]`, not the element's own entry, so a move of a nested element is not seen. | low (FreeCAD may refuse that `ElementList`) | `App::Link` `L` with `ElementList = [A]`. `A` is an `App::Link` array, `ShowElement = True`, `ElementCount = 2`. Move `A.ElementList[0].Placement` and recompute. Assert the cached record equals the fresh record. |
| NR-3 | The cache is keyed by document `Name` across close and reopen. The entry is reused only through a complete key, so it is stale only through RT-1. | low (same root as RT-1) | Fingerprint document A that holds `LinkArrayPath` (`ShowElement = False`). Close A. Make document B with the same `Name`, same box and same `Count`, but a longer path. Assert cached = fresh. |

Checked from source and code, with no finding:
- `LinkCopyOnChange`: the copy is a document object in `usable`.
- `Scale`, `ScaleVector`, `LinkTransform`, `LinkPlacement`: not `Output`, so they are hashed.
- `VisibilityList`, `ShowElement`: not `Output`. Array visibility reads `VisibilityList` (`Link.cpp` `extensionIsElementVisible`). The element `Visibility` (Output) does not reach the array shape.
- Link chains, and a link that sorts before its target: resolved first.
- A target replaced by a new object with the same `Name`: its brep hash is in the key.
- `App::Part`, group and `Body` targets: each has a pseudo-`Shape` through `Part.getShape` (`Services.cpp:196`), computed in the plain pass. A link to a group goes through `_ChildCache` and reads the same child visibility as the group shape.
- Cross-document links, and keyless links (round 2): computed anew and not stored.

Host checks: `tests/external/test_fingerprint_contract.py` and `test_contracts.py` → `155 passed`. This uses the repo venv, so these tests run against the repo `src`, not the export. Full external suite not re-run.

## Verdict

**FAIL.** RT-1 (high): a stale link entry makes the cached fingerprint digest say "unchanged" when the geometry changed. It also lets `_prove_rollback` prove the wrong state. The story added this; it is reproduced on host fakes that copy the FreeCAD 26.3 status rules. NR-1 must run in the container to confirm it on real FreeCAD.
