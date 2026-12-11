---
title: 'Reuse App::Link entries in the fingerprint cache'
type: 'feature'
created: '2026-12-10'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '{project-root}/_bmad-output/planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/design/verification-design.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** An `App::Link` `Shape` getter returns a new shape on every read, so the `isEqual` entry cache in `fingerprint()` misses on every link every call. On the reference document the cached fingerprint costs 3.8–4.7 s (research 2026-12-09).

**Approach:** Key a link entry on its linked object's entry from the same pass plus every non-output property of the link (AD-6), reuse the cached entry on a key match. Proofs and the `document_undo` check bypass the link cache.

## Boundaries & Constraints

**Always:** Digest bytes unchanged for an unchanged document (entry content and Name order unchanged). Mass properties stay on every entry. One `fingerprint()` implementation. A cross-document link, a link whose target has no entry, or a property that cannot be read is computed anew. `fresh=True` ignores every cache.

**Never:** No change to `contracts/` or JSON schemas. No hashing of document XML or tessellation. No new status member. No edit to the unstaged formatter-only files.

## I/O & Edge-Case Matrix

| Scenario | State | Behavior |
|---|---|---|
| Link unchanged | same key | cached entry reused, no serialize, no integrate |
| Link moved / moved back | `Placement`/`LinkPlacement` differs / equal | digest changes / digest restored |
| `ElementCount`, `LinkTransform`, `Scale*`, `PlacementList`, element `Placement`, sub-element link change | key differs | entry computed anew |
| Target shape changed | target entry hash differs | link entry computed anew |
| Link to object in other document, or to a sub-object (`Sketch.`) | — | computed anew every pass |
| `fresh=True`, `link_cache=False` | — | link entries computed anew |

</frozen-after-approval>

## Code Map

- `src/freecad_buddy/usecases/fingerprint.py` — `_entry` (`isEqual` reuse), `fingerprint(doc, fresh)` loop, `_ENTRY_CACHE` (per doc `Name`: name → (shape, entry)). Change: link entries keyed by a link key (token string), resolved after targets and after their `ElementList` elements; new param `link_cache=True`.
- Link key = SHA-256 over: target entry `brep_sha256`; for the link and each `ElementList` element, `dumpPropertyContent(prop)` (unzipped, full precision, deterministic, 0.6 ms per link) of every property whose `getPropertyStatus` has no `Output`. Probed on 26.3: moves by 1e-9 change `Placement`/`LinkPlacement` dumps; `touch` does not.
- `src/freecad_buddy/usecases/documents.py:670,678` — `document_undo` before/after fingerprints pass `link_cache=False`.
- `transaction.py:410,419` already `fresh=True`. `confirm.py:367`, `transaction.py:706,764` keep the link cache. `result_projection.py:69` unchanged (mass properties stay on entries).
- Tests: new `tests/infc/test_fingerprint_link_cache.py`; existing cache tests `test_verify_tools.py:199`, `test_document_undo.py:44` keep the `_ENTRY_CACHE` shape (document name → dict).

## Tasks & Acceptance

- [x] `fingerprint.py` — link key, resolve order, `link_cache` param -> AC1-AC4
- [x] `documents.py` — undo check `link_cache=False` -> AC5
- [x] `tests/infc/test_fingerprint_link_cache.py` -> AC1-AC6
- [x] Measure in one container session, n>=5 -> AC7; UAT smoke -> AC8

**Acceptance (Given/When/Then)**
1. Given a doc with a link, when the link moves, then the digest changes; when it moves back, the digest equals the first.
2. Given a link, when `ElementCount`, `LinkTransform`, `LinkPlacement`, `Placement`, `Scale` or a sub-element link change, then the digest changes each time.
3. Given a link to another document, when fingerprinted twice, then its entry is built twice.
4. Given an unchanged doc, when fingerprinted twice, then link entries are reused and the digest is equal to the `fresh=True` digest.
5. Given `document_undo` and the rollback proof, when they fingerprint, then the link cache is not read.
6. Given a moved link, when a mutation result is built, then `changed` lists the link (mass properties kept).
7. Given the reference copy in `fcb-desktop`, when `sketch_create` runs n>=5 at 3e2142b0 and at head in one session, then head is at least 50% lower.
8. Given the rebuilt image, when a typed mutation and `document_undo` run on a linked doc, then `verify_state` is `satisfied` and the screenshot shows the model.

## Verification

Container infc (full); ruff on the changed files; the five scripts checks; external tests in a `git archive` export; `scripts/automation/time_snapshot_phase.py` and `tests/uat/run/2026-12-10-s14-2-bench/fp_bench.py` for the numbers.
