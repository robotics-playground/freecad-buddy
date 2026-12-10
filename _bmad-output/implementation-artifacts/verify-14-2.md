# Verify report: Story 14.2 (App::Link reuse in the fingerprint cache)

Verifier: fresh verifier-14-2 (claude-opus-5-5, medium). Date 2026-12-10.
Branch `feat/gui-responsiveness-14-2`, head **a62105e6** (product fix e3f47350), base 37f81816.
The earlier partial report was at 1f21c248, not at a62105e6. Nothing from it is reused; every result below was run again at a62105e6.
Main tree not edited, except this report and the run folders `tests/uat/run/2026-12-10-s14-2-verify-r2/` and `tests/uat/run/2026-12-10-s14-2-uat-r2/` (not committed).
Evidence (scripts, logs, JSON): `tests/uat/run/2026-12-10-s14-2-verify-r2/`.

## 1. Build and image

| Step | Result |
| --- | --- |
| `uv run python scripts/build_addon.py --release` | `Successfully built dist/freecad_buddy-0.2.0-py3-none-any.whl` |
| `DOCKER_DEFAULT_PLATFORM=linux/amd64 docker compose -f tests/close-loop/docker/compose.yaml up -d --build` | `Image fcb-desktop:local Built`, container recreated |
| `docker exec -u cua fcb-desktop fcb-freecad start` | first call ran before xfce4-session was up (`no Qt platform plugin`); second call after the desktop came up: healthz `{"freecad_pid":621,...}` |
| FreeCAD in the image | `FreeCAD 26.3.0 Revision: 20261203` |
| Installed `Mod/FreeCADBuddy/.../usecases/fingerprint.py` | SHA-256 `71760b86f393…` = `git show a62105e6:src/freecad_buddy/usecases/fingerprint.py` |
| Installed `documents.py`, `transaction.py` | `12fa8ea0…`, `8f9bd6d0…` = a62105e6 |

The build packages the working tree. Its 3 dirty `src/` files (`contracts/fingerprint.py`, `hosts/gui_addon/bootstrap.py`, `usecases/sketches.py`) were read with `git diff`: line wraps only (decision 26). The story files are byte-equal to a62105e6.

## 2. Gates

| Gate | Where | Command | Result |
| --- | --- | --- | --- |
| ruff check | export of a62105e6 (`git archive`, `uv sync --extra dev`) | `uv run ruff check .` | `All checks passed!` |
| ruff format | export | `uv run ruff format --check` on `fingerprint.py`, `documents.py`, `test_fingerprint_link_cache.py` | `3 files already formatted` |
| scripts | export | `check_imports`, `check_status_vocab`, `check_provenance`, `check_skill_shape`, `gen_schemas --check` | all exit 0 |
| external | export | `uv run pytest tests/external -q` | `15 failed, 2146 passed, 6 skipped` in 97 s. The 15: `test_fcb_cua_wrapper.py` ×13, `test_fcb_py_wrapper.py` ×2 (`mapfile` missing in macOS bash 3.2), all in `plan-epic-14.md` Appendix A. No other failure. `freecad-buddy-workdir/` was made in the export only, not in the repo. |
| infc full | container, export copied to `/tmp/fcb-verify-142b/head` | `freecadcmd -u … -s … /tmp/fcb-verify-142b/head/tests/run_tests.py` | `Ran 1599 tests in 226.010s` `OK (skipped=1)`, exit 0 (`infc-full.log`) |
| e2e sweep | host uv env → container H1 | `uv run python scripts/automation/run_mcp_e2e.py` | `29/29 checks passed` (`e2e.log`) |
| edge sweep | host uv env → container H1 | `uv run python scripts/automation/run_mcp_edge_cases.py` | `14/14 edge checks passed` (`edge.log`) |

## 3. Falsification (own mutants)

Mutants: `make_mutants.py` on a clean export of a62105e6, copied to `/tmp/fcb-verify-142b/mut/<name>` in the container. Each runs `infc.test_fingerprint_link_cache`, `infc.test_document_undo`, `infc.test_mutation_protocol` (122 tests) through `runmods.py`. Logs: `mutants/<name>.log`.
Control `f0-control` (unchanged head): `Ran 122 tests … OK`.

| # | Mutant | Edit | Result |
| --- | --- | --- | --- |
| f1 | `Part::LinkArray*` allowed back into `_is_link` | `_LINK_TYPES` + the 6 `Part::LinkArray*` TypeIds | **red**, 2 fail: NR-1 `…datum_axis_of_a_polar_array_moves`, `…class_only_App_Link_and_its_element_as_a_link` |
| f2 | `Output` filter re-added to the key | `if name in _KEY_EXCLUDED_PROPERTIES or "Output" in member.getPropertyStatus(name)` | **survives** (122 OK). Equivalent mutant, see 3.1 |
| f12 | f1 + f2 (the round-2 behaviour) | both edits | **red**, 2 fail (NR-1 and the class test) |
| f3 | target entry dropped from the key | `digest.update(usable[target.Name]["brep_sha256"]…)` → `pass` | **red**, 2 fail (`…target_geometry_changes`, `…target_of_the_chain_changes`) |
| f4 | `LinkTransform` ignored | `or name == "LinkTransform"` in the skip | **red**, 1 fail (`…LinkTransform_changes_alone`) |
| f5 | sub-object guard removed | drop `or _names_sub_object(member)` | **red**, 2 fail (`…names_a_sub_object`, `…sketch_it_names_changes_inside_an_unchanged_body`) |
| f6 | `document_undo` ignores `link_cache=False` (both calls) | `fingerprint(document, link_cache=False)` → `fingerprint(document)` ×2 | **red**, 2 fail (`…true_digest_before_the_undo…poisoned`, `…bypass_the_link_cache_in_both_fingerprints…`) |
| f6b | "before" call only | 1 edit | **red**, 2 fail (same two) |
| f6c | "after" call only | 1 edit | **red**, 1 fail (spy test) |
| f7 | rollback proofs read the cache | `transaction.py` `fingerprint(document, fresh=True)` and `fingerprint(restored, fresh=True)` → no `fresh` | **red**, 2 fail (`…prove_the_rollback_on_fresh_entries…poisoned`, `test_mutation_protocol …hash_once_after_the_abort…`) |
| f7b | first proof call only | 1 edit | **red**, 2 fail (same two) |
| f8 | key ignores array elements | `_members` returns `[obj]` | **survives** (122 OK). Real fault, test gap D1, see 3.2 |

All 7 mutants the lead named turn a test red (f1, f3–f7; f2 only together with f1, see 3.1).

### 3.1 f2 is an equivalent mutant
`probe_f2_f8.py` (container, head): the properties with `Output` status are
```
OUTPUT App::Link ['Label2', 'Visibility']
OUTPUT App::LinkElement ['Label2', 'Visibility']
```
Now that only `App::Link` and `App::LinkElement` are keyed, the filter drops `Label2` (already excluded) and `Visibility`. Neither one moves the link shape (array visibility reads `VisibilityList`, red team "checked, no finding"). So f2 changes no result, and no test can kill it. NR-1 dies only when `Part::LinkArray*` is also a link (f12). Not a defect.

### 3.2 f8 is a real fault that no test catches (D1)
`probe_f2_f8.py`, warm cache (two passes), then `ElementList[0].Placement` y=7, recompute:
```
head  F8 Link cached com [5.5, 8.5, 5.0] fresh com [5.5, 8.5, 5.0]  -> equal
f8    F8 Link cached com [5.5, 5.0, 5.0] fresh com [5.5, 8.5, 5.0]  -> STALE
```
Head code is correct. `test_Should_rebuild_the_link_When_an_array_element_moves` (`tests/infc/test_fingerprint_link_cache.py:172`) has no warm-up pass, so its "before" is the first pass on an array document; the target `Box` serializes differently on pass 1 and on a fresh pass (see 4, `probe_drift.py`), so the key changes for that reason and the test passes on f8. Same gap as at 1f21c248 (old m7). Fix (test only): fingerprint twice before the change, or assert the link entry equals a `fresh=True` pass after the change.

## 4. Independent check of Q4/Q5 (live GUI bridge, `freecad-buddy-docker`)

Document `verify142b_plainlink`: `feature_part_primitive` box `Base` 20×10×5; `script_exec` adds `App::Link` `BaseLink` at x=30 → pre-op digest **df3f86f3…**.
- `feature_set_parameters BaseLink Placement y=-25` → `fingerprint_after cd0a5b33…`, `changed: [{"name":"BaseLink","volume":1000,"area":700,"com":[40,-20,2.5]}]` (only the link, mass properties present), `touched: ["BaseLink"]`, `undo_steps: 1`.
- `document_undo expect_fingerprint=df3f86f3…` → `fingerprint_before cd0a5b33…` (= post-op), `fingerprint_after df3f86f39372009eadf4f46f7d4ec50e3d2d100fa175d86e3a18e311a4a7ec7e` (= pre-op, **byte-exact**), `matches_pre_op: true`. **PASS.**

Document `verify142b_links` (box + `BaseLink` + 2-element link array `BaseArray`): the move lists only `BaseLink` in `changed`; `document_undo` gives `matches_pre_op: true`, but the digests are not byte-equal (pre-op `b99eaa9e…`, after undo `e77b50e8…`; post-op `cce0bc54…`, undo "before" `e58975a7…`). Read-only probe after the undo (`script_exec`, `recompute: false`): every link entry (`BaseLink`, `BaseArray`, `_i0`, `_i1`) is equal in the cached, `link_cache=False` and `fresh=True` passes. Only the plain `Base` box differs: `b2f7628e` from the plain `isEqual` cache, `e77cd41e` fresh. `probe_drift.py` shows the same at base 37f81816 and at head: `pass1 9f7120af pass2 9f7120af fresh 07c26b95`. So it is the pre-existing plain-object cache keeping the first serialization of an array target (D2), not the link cache. `matches_pre_op` holds through the held record's geometric invariants, as `document_undo` documents.

## 5. Q6 (digest format without links)

`probe_q6.py` (box, cylinder, cut, sphere; no link), fresh and cached digest per tree:
```
37f81816  b4d4ee647a2fb921faac0dffa8a9ea06cb55a77c6893b67a1e432d3cf11ffd7f  (both)
a62105e6  b4d4ee647a2fb921faac0dffa8a9ea06cb55a77c6893b67a1e432d3cf11ffd7f  (both)
```
Equal. Also the reference copy (3 links) has the same digest at 3e2142b0 and at head: `5115aea5e285…` (`fp-base.json`, `fp-head.json`).

## 6. Q7 timing (CAP-1)

One container session (`timing.sh`). GUI FreeCAD stopped first (`fcb-freecad stop`, `ps` showed no FreeCAD), nothing else ran. Copy `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd` (git-ignored by `.gitignore:1:*.FCStd`, 123 objects, 3 links, never saved; the original reference was not opened). Same tool for both trees: the head `scripts/automation/time_snapshot_phase.py` (SHA-256 `aa1c8c3b…`) placed next to each tree's `src` (`/tmp/fcb-verify-142b/3e2142b0`, `/tmp/fcb-verify-142b/head`). `FCB_TIMING_PHASES=sketch_create`, `FCB_TIMING_N=5`, private profile per run, runs alternated base, head, base, head. Fingerprint: `fp_bench.py` (cold, cached n=5, fresh n=5), `FCB_SRC` per tree.

| Measure | 3e2142b0 | a62105e6 | Change |
| --- | --- | --- | --- |
| `sketch_create` tool, run 1 median (n=5) | 25.683 s | 2.212 s | |
| `sketch_create` tool, run 2 median (n=5) | 26.398 s | 2.083 s | |
| `sketch_create` tool, pooled median (n=10) | **26.077 s** | **2.147 s** | **−91.8 %** |
| `sketch_create` tool, pooled mean (n=10) | 26.331 s | 2.164 s | −91.8 % |
| `sketch_create` cold call | 41.8 / 42.4 s | 25.9 / 26.7 s | |
| snapshot inside the call, pooled median | 10.807 s | 1.946 s | Story 14.1 |
| `fingerprint` cached, median (n=5) | 7.470 s (max 7.924) | **0.004 s** (max 0.016) | −99.9 % |
| `fingerprint` fresh, median (n=5) | 23.154 s | 23.595 s | same (no cache) |
| digest | `5115aea5e285…` | `5115aea5e285…` | equal |

Link hit rate at head (`hit_rate.py`, second pass on the copy): keyed links `print_core_with_deck`, `print_sensor_option1`, `print_sensor_option2`; link-extension objects not keyed: none; entries rebuilt on the second pass: **none** (3/3 links reused); link entries equal to a fresh pass: `true`.

**Q7 PASS**: 91.8 % less at the head (bar ≥ 50 %). The gain splits into Story 14.1 (snapshot 10.8 s → 1.9 s) and Story 14.2 (two cached fingerprints per call, 7.5 s → 0.004 s each).

## 7. UAT

Run `tests/uat/run/2026-12-10-s14-2-uat-r2/` (`BRIEF.md`, `report.md`, `evidence/`), fresh UAT Runner subagent (sonnet, low), FreeCAD 26.3 GUI in `fcb-desktop`. The runner had no file write, so the verifier saved its report as `report.md`. Verifier read the link and array screenshots and `tc-02-14-after.png`.

| Case | Final grade | Note |
| --- | --- | --- |
| TC-02-14 | FAIL (harness limit) | MCP checks pass; the Model tree did not expand under `cua-driver` (toggle hit the root). Not a product defect. |
| TC-05-04 | PASS | `touched=[Fillet, Body]` |
| TC-05-13 | FAIL (test-case defect) | data checks pass; golden box opens in TOP view, so 3 edge lengths cannot show |
| TC-08-06 | PASS | `matches_pre_op` true for both forms |
| TC-08-21 | PASS, 1 leg NOT RUN | `view_fit.nothing_to_frame` on an empty doc |
| TC-20-01 | PASS | |
| S14-2-LINK | PASS | `changed` = `BaseLink` only, undo `fingerprint_after` = P exactly; before = after-undo by eye; moved image shows -Y shift |
| S14-2-ARRAY | PASS on the RT-1 Thens; last Then FAIL, cause pre-existing (D2) | axis turn changes the digest and lists `Array`; screenshots show the array in a new arrangement. Cached ≠ fresh only on the plain `Base` box: base-commit code in the same GUI process gives the same cached digest `6f71be467379` and the same stale `Base` `e7bedae4` (fresh `0440e789`). The `Array` entry is equal cached and fresh (`50734edb`). |

Own Q9 check: on `verify142b_vs` (box + `BaseLink`), `verify_state` pid 12332 window 46137433, `label_contains: "BaseLink"` → `status: satisfied`, `matches: 2`. End state: FreeCAD pid 12332 running, `document_list` empty.

## 8. AC map

| Q | Result | Evidence |
| --- | --- | --- |
| Q1 key = target entry + every input property of link and elements | PASS | f3, f4 red; infc `LinkInputTest` per property; code `_link_key` hashes every property but `Label`, `Label2`. Gap D1 for element moves on a warm cache (f8 survives). |
| Q2 changed target never served from cache | PASS | f3 red (2 tests) |
| Q3 cross-document, no target entry, read error, sub-object computed anew | PASS | `CrossDocumentLinkTest`, `ConservativePathTest`; f5 red |
| Q4 proofs and `document_undo` never read the link cache | PASS | f6/f6b/f6c and f7/f7b red; live undo byte-exact (section 4) |
| Q5 mass properties on every entry; `changed` lists a moved link | PASS | live `changed: [{"name":"BaseLink","volume":1000,"area":700,"com":[40,-20,2.5]}]` |
| Q6 link-free digests unchanged | PASS | section 5; `LinkFreeDigestTest` |
| Q7 CAP-1 ≥ 50 % less | PASS | −91.8 % (section 6) |
| Q8 host gates + full infc green | PASS | section 2 (only Appendix A failures) |
| Q9 UAT smoke | PASS | S14-2-LINK pass, screenshots inspected, own `verify_state` `satisfied` (section 7). The two UAT FAILs are a harness limit and a test-case defect; the S14-2-ARRAY last Then fails for pre-existing D2. |
| Q10 no host FreeCAD; copy not committed; formatter files untouched | PASS | every FreeCAD run was in `fcb-desktop`; copy git-ignored; `git status` shows the same 27 modified files as at the start (the formatter-only files plus the leader's and user's files), nothing staged, HEAD still a62105e6 |

RT-1 (red team, high): fixed. NR-1 (`Part::LinkArrayPolar` on a datum axis) is green at head and red on f1 and f12. The red team's `LinkArrayPath` and two-pass `LinkArrayLinear` cases have no test, but `_is_link` is an exact TypeId match, so every `Part::LinkArray*` type takes the plain `isEqual` path that base already used.

## 9. Defects

| Id | Severity | Finding | Action |
| --- | --- | --- | --- |
| D1 | low (test gap) | f8 (`_members` returns `[obj]`) survives the suite though it serves a stale link entry on a warm cache. `test_fingerprint_link_cache.py:172` has no warm-up pass. | Test-only fix: two passes before the change, or compare with `fresh=True` after. |
| D2 | low (pre-existing, not 14.2) | Plain-object `isEqual` cache keeps the serialization a shape had when first cached; the serialization of a box changes once an array links it. Seen headless with an `App::Link` array (`Base` `9f7120af` cached vs `07c26b95` fresh) and in the GUI with `Part::LinkArrayPolar` (`e7bedae4` vs `0440e789`); same numbers with base 37f81816 code. Effect: cached digest ≠ fresh digest on such documents; `document_undo` there matches by invariants, not byte-exact. Link entries are always correct. | None for 14.2. Record for a later story if byte-exact digests are wanted. |
| D3 | low (test-case defect) | TC-05-13 expects 3 visible edge lengths, but the golden box opens in TOP view. | Fix the test case (Story owner of the UAT suite). |
| H1 | harness | TC-02-14: `cua-driver` toggle on `OuterPart` selected the document root; tree not expanded. | Harness follow-up, not 14.2. |
| N1 | info | f2 (Output filter) is an equivalent mutant now: only `Label2`, `Visibility` are `Output` on `App::Link`/`App::LinkElement`. | None. |

## 10. Verdict

**PASS** for Story 14.2 at a62105e6. Q1–Q10 pass. RT-1 is fixed (NR-1 green; red on f1 and f12; GUI array case gives the right `Array` entry). CAP-1: `sketch_create` −91.8 % (26.08 s → 2.15 s), cached fingerprint 7.47 s → 0.004 s, 3/3 links reused on the reference copy.
Open, none blocking: D1 (test gap, test-only fix), D2 (pre-existing plain-cache serialization drift), D3 (test-case defect), H1 (harness).
Container left running: FreeCAD pid 12332, no open documents.
