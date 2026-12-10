# Build report: Story 14.2 (reuse App::Link entries in the fingerprint cache)

Branch `feat/gui-responsiveness-14-2` from `feat/gui-responsiveness` @ 37f81816. Spec `spec-14-2-link-aware-fingerprint-cache.md`. Quality bar `quality-bar-14-2.md`.
Commits: d1671238 (link key, `link_cache`, undo bypass, tests), 25118e08 (validator hashes), 8e659b1d (review patch), 69ae1440 (validator hashes after the patch), plus the records commit.

## Change
- `usecases/fingerprint.py`: `fingerprint(doc, fresh=False, link_cache=True)`. A link (`App::Link`, `App::LinkElement`, no stored `Shape` property) is resolved after the objects it reads. Key = SHA-256 over, for the link and each `ElementList` element: the `brep_sha256` of the linked object's entry from the same pass, and `dumpPropertyContent` (unzipped, full precision) of every property without the `Output` status. Computed anew: link to another document, target with no entry, link naming a sub-object (`Sketch.`), unreadable property. Without a key the entry keeps the `isEqual` reuse.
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
