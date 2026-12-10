# UAT r1: Story 14.7b stale-shape warnings

Build: 3fe4bc92, addon in the `fcb-desktop` image, FreeCAD 26.3 GUI (pid 363). Runner: fresh UAT Runner subagent (sonnet, low), brief `brief.md`. The verifier saved this report from the runner's hand-back (the runner may not write report files) and read the captures `a2-after-deferred-edit.png` and `a3-after-recompute.png`.

Totals: 20 rows, 19 PASS, 1 FAIL (test case), 0 NOT RUN. One sub-assertion NOT RUN (TC-07-09 pixel size comparison). End state: `document_list` empty, FreeCAD running.

## Part A: live stale-warning case

| Step | Result | Evidence | Note |
|------|--------|----------|------|
| A1-A3 build | PASS | `evidence/a-responses.md` | Sketch dof 0; Pad and Fillet OK |
| A4 capture | PASS | `evidence/a1-before-edit.png` | Body (Origin, Pad with Profile, Fillet) and LoneBox; block with one rounded vertical edge plus a small cube. Tree expand needed a foreground click plus `press_key Right` |
| A5 deferred edit | PASS | `evidence/a-responses.md` | OK, `post_verify.deferred: true`, `unverified: ["Body","Pad"]` |
| A6 capture | FAIL (test case) | `evidence/a2-after-deferred-edit.png` | Block still 8 mm high; `verify_state` on `Pad` satisfied. FreeCAD 26.3 shows no touched mark in the tree; the Recompute toolbar button turns active. Brief expectation was wrong |
| A7 export_step | PASS | `evidence/a-responses.md` | One `stale.unverified`, `objects: ["Pad"]`, text `Pad (unverified)`. First try failed `Error writing to file` because `/tmp/uat147b` did not exist (harness); created, retry OK |
| A8 verify_shape Fillet | PASS | same | Verdict OK, same warning |
| A9 query_mass_properties Fillet | PASS | same | OK, same warning |
| A10 verify_export_step | PASS | same | Verdict OK, same warning |
| A11 LoneBox mass + verify_shape | PASS | same | OK, no `warnings` key |
| A12 document_recompute | PASS | same | OK, `unverified: []` |
| A13 capture | PASS | `evidence/a3-after-recompute.png` | Block taller (12 mm), Recompute button grey. `verify_state` on `Fillet` satisfied |
| A14 after close | PASS | `evidence/a-responses.md` | bbox [20,10,12] OK, volume 2389.7, export OK, no `warnings` key in all three |
| A15 document_close | PASS | — | — |

Verifier read of the captures: `a2` shows the shorter block and the active (blue) Recompute button; `a3` shows the taller block and the grey Recompute button. Both match the runner's description.

## Part B: TC-07 regression

| TC | Result | Evidence | Note |
|----|--------|----------|------|
| TC-07-04 | PASS | `evidence/b-tc-07-04-after.png` | `Recompute clean: no errors.`; box with a round hole |
| TC-07-05 | PASS | `evidence/b-tc-07-05-after.png` | AP242 and AP214 OK, `verified:false`, bytes match disk (6889, 6854), `AP203` refused, re-import volume 6000 |
| TC-07-06 | PASS | `evidence/b-tc-07-06-after.png` | STL and 3MF 976 facets each, trimesh 976/976; angular 0 refused, no file |
| TC-07-07 | PASS | `evidence/b-tc-07-07-after.png` | Four checks, `{rel:0.001}`, volume 15214.6 |
| TC-07-08 | PASS | `evidence/b-tc-07-08-after.png` | 12 checks, oracles agree; truncated file SPEC_FAILED; trimesh `True True 6000.0` |
| TC-07-09 | PASS | `evidence/b-tc-07-09-after.png` | lib3mf, trimesh, self-read pass; unit 1. NOT RUN: pixel size comparison; script bbox 10 x 10 x 20 mm used instead |
| TC-07-17 | PASS | `evidence/b-tc-07-17-before.png`, `evidence/b-tc-07-17-after.png` | Bogus, empty and foreign ids refused; file intact |
| TC-07-21 | PASS | `evidence/b-tc-07-21-after.png` | Three writes `verified:false`; verifiers OK; zero-byte STL SPEC_FAILED |

No `stale.*` warning in any Part B result.

FINDINGS:
- A6 (test case): FreeCAD 26.3 in the container shows no touched mark in the Model tree after a deferred edit; only the Recompute toolbar button changes. Name that button in the expectation.
- A5 (note): `unverified` is `["Body","Pad"]`; the warnings name only `Pad` (Body is not in the Fillet's dependency closure).
- TC-07-08, TC-07-21 (low, harness): on a corrupt STL, `trimesh_stl.readable` fails on the wrong cause (`No module named 'charset_normalizer'`; `'Scene' object has no attribute 'is_watertight'`). Verdict still SPEC_FAILED (fails closed).
- Harness: right after the host rewrote `tc-07-08-legs.stl`, the container's first read saw 0 facets; a later read saw 12.

End state: `document_list` empty; FreeCAD pid 363 running.
