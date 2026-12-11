# Build report: Story 14.2 (reuse App::Link entries in the fingerprint cache)

Branch `feat/gui-responsiveness-14-2` from `feat/gui-responsiveness` @ 37f81816. Spec `spec-14-2-link-aware-fingerprint-cache.md`. Quality bar `quality-bar-14-2.md`.
Commits: d1671238 (link key, `link_cache`, undo bypass, tests), 25118e08 (validator hashes), 8e659b1d (round 1 patch), 69ae1440 (hashes), 50cc144e (records), 7897809a (round 2 patch), df7c6fc5 (hashes; head before this records update).

## Change
- `usecases/fingerprint.py`: `fingerprint(doc, fresh=False, link_cache=True)`. A link (`App::Link`, `App::LinkElement`, no stored `Shape` property) is resolved after the objects it reads. Key = SHA-256 over, for the link and each `ElementList` element: the `brep_sha256` of the linked object's entry from the same pass, and `dumpPropertyContent` (unzipped, full precision) of every property without the `Output` status. Computed anew on every pass and not stored in the cache: link to another document, target with no entry, link naming a sub-object (`Sketch.`), unreadable property.
- `usecases/documents.py:670,678`: the `document_undo` before and after fingerprints use `link_cache=False`. Rollback proofs already use `fresh=True` (`transaction.py:410,419`).
- `benchmarks/_registry/validators.yaml`: `verify_shape` re-scored on 26.3 (11/11 detected, false_alarm 0); `fingerprint` hash refreshed (no fault case targets it).
- Not touched: the 23 unstaged formatter files, `contracts/`, schemas.

## Measurements (fcb-desktop, FreeCAD 26.3, copy of the reference document, 123 objects, 3 links)
| Metric | Before (3e2142b0 src) | After | Change |
| --- | --- | --- | --- |
| fingerprint cached, median n=5 | 7.45 s | 0.004 s (final head, `fp-head2.json`) | -99.9% |
| fingerprint fresh, median n=5 | 23.07 s | 22.54 s | unchanged (proofs stay honest) |
| digest of the document | 5115aea5e285 | 5115aea5e285 | identical (Q6 on real data) |
| `sketch_create`, median n=5, session A | 25.98 s (`sk-base.json`) | 2.18 s at d1671238 (`sk-head.json`) | -91.6% |
| `sketch_create`, median n=5, session B (rebuilt image) | 25.41 s (`sk-base2.json`) | 2.08 s at 69ae1440 (`sk-head2.json`) | **-91.8%** |
CAP-1 (at least 50% faster than the same-session 3e2142b0 value): PASS. The ratio holds 14.1 and 14.2 together; the 14.1 snapshot part is 1.9 s of the 2.08 s.
Method: baseline src exported with `git archive 3e2142b0 src` into `/tmp/fcb-base-3e2142b0` in the container; same tool `scripts/automation/time_snapshot_phase.py` (`FCB_TIMING_PHASES=sketch_create`), same copy `2026-12-09-s14-1-baseline/copy.FCStd`, private `/tmp` profile per run. Scripts: `tests/uat/run/2026-12-10-s14-2-bench/`.

## Verification
- Full infc in the container: `Ran 1595 tests ... OK (skipped=1)` (`2026-12-10-s14-2-infc/full2.log`; first run 1591 OK, `full.log`). New file `tests/infc/test_fingerprint_link_cache.py`: 27 tests (move and move back; Placement, ElementCount, LinkTransform, LinkPlacement, Scale, element, sub-element each rebuild; digest differs where geometry moves; target change rebuilds in the same pass; chain with `AChain` sorting before its target; cross-document; unreadable property; datum target; sub-object; poisoned cache vs `fresh`, `link_cache=False`, `_prove_rollback`, `document_undo` (digest before, and both calls get `link_cache=False`); `changed_objects` lists the moved link; link-free digest equals an independent recomputation).
- `ruff format` and `ruff check` on the three changed files: clean. Five scripts checks (`check_imports`, `check_skill_shape`, `check_status_vocab`, `check_provenance`, `gen_schemas --check`): exit 0.
- External tests in a `git archive HEAD` export: 15 failed / 2146 passed / 6 skipped. The 15 are the host-environment wrapper tests (`test_fcb_cua_wrapper.py` 13, `test_fcb_py_wrapper.py` 2; `mapfile` missing in macOS bash 3.2). Before the hash refresh 2 more failed (`test_leg_b_is_current_for_the_committed_g2_scores`, `test_should_hash_verify_shape_like_its_scorer...`); the re-score fixed them.
- UAT smoke on the rebuilt image (run `2026-12-10-s14-2-uat/`): document with a Part box and an `App::Link`; `script_exec` added the link (`changed`: BaseLink, com x 40); `feature_set_parameters` moved it (com [10,30,2.5], `changed` lists BaseLink); `document_undo` with `expect_fingerprint` gave `matches_pre_op: true`, `fingerprint_after` df3f86f3 equal to the pre-move digest; typed `sketch_create` OK. `cua-driver-docker` `verify_state` on the Model tree = `satisfied`. Screenshots read: `01-after-undo-and-sketch.png` (tree Base, BaseLink, uat_sketch; two boxes), `02-final-build-after-undo.png` (final build: tree Base, BaseLink; two boxes, link offset on X). The container ends with FreeCAD running and no open document.
- Not verified: mutants against the new tests (left to the verifier); a Body-linked sub-object case in a real document (the sub-object path is pinned with a stand-in object).

## Review (three fresh lenses on 37f81816..HEAD at d1671238: Blind Hunter opus high, Edge Cases Hunter opus high, Verification Gap Finder sonnet medium)
| # | Finding | Verdict | Route |
| --- | --- | --- | --- |
| 1 | Link to a sub-object (`Body`, `Sketch.`): key reads only the top object's entry, so a stale entry can be served (Blind, Edge) | high, real | patched: key is `None` for a dotted sub-name; test with a stand-in |
| 2 | A link without a key lost all `isEqual` reuse; a link-extension object with a stored `Shape` (Draft array) regressed (Blind) | medium | patched: keyless entries keep `isEqual`; `_is_link` excludes objects with a `Shape` property |
| 3 | `resolve_link` called `shape.isNull()` without the guard of the main loop (Edge) | low | patched |
| 4 | `_link_dependencies` could raise out of `fingerprint()` (Blind); duplicated member list | medium | patched: guarded; `_members` helper |
| 5 | `document_undo` after-fingerprint bypass not pinned (Gap) | medium | patched: spy asserts both calls get `link_cache=False` |
| 6 | Unreadable property, no-entry target, sub-object path untested (Gap, Blind) | medium | patched: three tests |
| 7 | AC6 test rebuilt `changed` itself; AC2 asserted only the rebuild (Gap, Blind) | low | patched: `result_projection.changed_objects`; digest asserts where geometry moves |
| 8 | Temp folder leak in the cross-document test (Blind, Edge) | low | patched: `addCleanup(rmtree)` |
| 9 | `Label` and other static-output properties (status int, not the string `Output`) are hashed: a rename rebuilds the link (Edge) | low, perf only | accepted: a miss is the safe side |
| 10 | Array elements are dumped twice per pass (Blind) | low | accepted: about 0.5 ms per element |
| 11 | `fingerprint()` long method with a closure; no cycle test (Blind) | low | accepted: the closure shares five locals; cycle guard is a set check |
| 12 | `fingerprint` validator has no fault case; hash refreshed only (Gap, Blind) | low | accepted: no fault suite exists for it (`not_scored`) |
| 13 | `_prove_rollback` baseline `fp_before` is built with the link cache (Edge) | maybe-false | accepted: AD-6 puts the gate fingerprint on the link cache; with finding 1 fixed the key is sound |
| 14 | Spec status stale (Blind) | low | patched: spec marked done |

## Differences from documents
- AD-6 says "every property except outputs such as Shape". In 26.3 a link has no `Shape` property (it is a getter), and the output status of a static property can read as an integer, not `Output`; the key excludes the properties whose status list holds `Output` and hashes the rest. Doc and code agree in effect; no doc change proposed.
- verification-design §2.3 and the spine do not name the sub-object case; this build computes it anew. A doc line may be added by the leader.

## Left for the leader
Containers: `fcb-desktop` up, FreeCAD pid listed by `fcb-freecad status`, no open document. `dist/addon` holds the 69ae1440 build.

## Round 2 (three new lenses on d1671238..69ae1440: Blind Hunter opus high, Edge Cases Hunter opus high, Verification Gap Finder sonnet medium)
Product patch 7897809a: 15 changed lines in `fingerprint.py` (under the 60-line bar), so no round 3.
| # | Finding | Verdict | Route |
| --- | --- | --- | --- |
| R2-1 | A link without a key still read the `isEqual` cache, so `link_cache=False` and the cross-document rule did not hold for it (Blind, Edge) | medium, real | patched: a keyless link is computed anew and not stored; test asserts `Remote` is absent from the cache |
| R2-2 | The sub-object stub test passed without the fix (`PropertiesList` missing, the `except` returned `None`) (Blind, Edge, Gap) | high for the test, real | patched: stub carries the properties, string and list forms, a `Face1` control that gets a key. Mutant M1 (guard removed): 2 tests fail |
| R2-3 | No real-FreeCAD test for the sub-object bug (Blind, Gap) | medium | patched: Body with a Pad, an unused sketch, link to `Unused.`; the sketch changes, the link is rebuilt and equals a fresh pass |
| R2-4 | `_is_link` Shape carve-out and removed target untested (Blind, Gap) | medium | patched: stub test for the carve-out; removed-target test (record equals a fresh pass) |
| R2-5 | Comments and docstrings stale after round 1 (Blind) | low | patched |
| R2-6 | LinkTransform case asserted nothing about the digest; positional flag (Blind, Edge, Gap) | low | patched: test asserts the digest stays equal (box at origin, identity `LinkPlacement`); helpers renamed, no flag |
| R2-7 | Old `changed` test compared `brep_sha256` of other objects; the new one did not (Edge) | low | patched: `Box` entry equal before and after |
| R2-8 | Undo "after" bypass checked by a call spy only (Blind, Gap) | low | accepted: the `before` call has a poisoned-cache test; the `after` pass runs right after the `before` pass rewrote the cache, so a poison cannot survive between them; the spy now records the `link_cache` value and tolerates positional calls |
| R2-9 | `validators.yaml` hash bump has no run evidence (Blind, Gap) | low | patched for `verify_shape`: scorer log `2026-12-10-s14-2-infc/score_verify_shape.log` (11/11, false_alarm 0). `fingerprint`: no fault case exists (`not_scored`); hash refresh only, accepted |
| R2-10 | Cross-document rebuild relies on FreeCAD's getter breaking `isEqual` (Edge, low confidence) | low | closed by R2-1: a keyless link no longer reads the cache |
Mutants run in a container copy (`/tmp/mut14-2`): M1 drop the sub-object guard (2 tests fail), M2 drop the target hash from the key (2 fail), M3 ignore `link_cache` (3 fail).
Round 2 evidence: full infc `Ran 1598 tests ... OK (skipped=1)` (`full3.log`); 30 tests in the new file; external in an export 15 failed (wrapper tests only) / 2146 passed; ruff clean; 5 scripts checks exit 0.
Re-measurement after round 2 on the rebuilt image, same session, n=5: `sketch_create` 25.18 s @3e2142b0 (`sk-base3.json`) -> 2.10 s @df7c6fc5 (`sk-head3.json`), -91.7%; cached fingerprint 0.004 s, digest 5115aea5e285 (`fp-head3.json`). The container is up, FreeCAD running, no open document; `dist/addon` holds the df7c6fc5 build.

## Round 3 (red team RT-1, triage `triage-14-2-r3.md`)
- NR-1 (`LinkArrayTest`, polar array on a datum `App::Line`, `ShowElement=False`, the axis moves): RED on 1f21c248 (`r3red.log`: cached entry differs from a fresh pass); GREEN on e3f47350 (`r3green.log`, 188 tests OK across link-cache, undo, verify_tools and mutation_protocol modules).
- Fix e3f47350: `_is_link` is true only for `App::Link` and `App::LinkElement` (exact TypeIds); every other link-extension object, `Part::LinkArray*` included, keeps the `isEqual` path. The key hashes every property except `Label` and `Label2` (names, no geometry input); the `Output` filter is gone. Product change: 15 added, 16 removed lines in `fingerprint.py`.
- Reference copy: 3 keyed links (`print_core_with_deck`, `print_sensor_option1`, `print_sensor_option2`), no other link-extension object, 0 entries rebuilt on the second pass (`hit-r3.json`): the hit rate holds at 3 of 3.
- `sketch_create` n=5, container shared with the verifier at the time: 33.71 s @3e2142b0 (`sk-base4.json`) -> 3.07 s @e3f47350 (`sk-head5.json`), -90.9%.

## Round 4 (verifier lows D1, D3; triage `triage-14-2-r4.md`; test-only)
- R4-1: `test_Should_rebuild_the_link_When_an_array_element_moves` had no warm cache. The first two passes after `ElementCount = 2` rebuild `Link` (idle `_rebuilt` shows `['Link']` after one pass; `[]` after two). The test now fingerprints twice, asserts `"Link"` not in `rebuilt_idle`, and then moves `ElementList[0]`.
- Proof in container copy `/tmp/fcb-infc-142r4` (export of a62105e6 plus the edited test; removed after the run), `test_fingerprint_link_cache` only:
  - Old test, f8 (`_members` returns `[obj]`): `Ran 31 tests ... OK` (mutant survives).
  - New test, f8: `FAIL ... array_element_moves`, `AssertionError: 'Link' not found in ['Link_i0']`; `Ran 31 tests`, `FAILED (failures=1)`.
  - New test, head: `Ran 31 tests in 0.589s`, `OK`.
- R4-2: TC-05-13 visual step now expects one shaded rectangle with two visibly different edge lengths (10 mm by 20 mm). The golden box opens in TOP view and looks down the 30 mm edge. Not checked through MCP on the fixture; reasoning from D3 (observed TOP view).
- Gates: `ruff format` and `ruff check` on the test file clean; external suite in an export of a62105e6 plus the two edits: 15 failed (13 `test_fcb_cua_wrapper.py`, 2 `test_fcb_py_wrapper.py`, bash 3.2 `mapfile`, Appendix A) / 2146 passed / 6 skipped.
