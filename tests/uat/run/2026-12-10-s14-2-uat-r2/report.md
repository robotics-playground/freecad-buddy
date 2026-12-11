# UAT r2 report: Story 14.2 (head a62105e6, FreeCAD 26.3 in `fcb-desktop`)

Runner: fresh UAT Runner subagent (sonnet, low), brief `BRIEF.md`. The runner could not write files, so the verifier saved its report here and added the verifier grading (column "Final").

| Case | Priority | Runner | Final | Evidence | Note |
|---|---|---|---|---|---|
| TC-02-14 | Medium | FAIL (harness limit, visual only) | FAIL (harness limit) — not a product defect | tc-02-14-after.png, tc-02-14-expanded.png, tc-02-14-expanded2.png | All MCP checks pass. Model tree stayed collapsed (`OuterPart` toggle hit the root), so the nested-tree visual is unmet. Verifier saw `tc-02-14-after.png`: two whole cubes (target + link), tree collapsed at `OuterPart`. |
| TC-05-04 | High | PASS | PASS | tc-05-04-after.png | `touched=[Fillet, Body]`, no Sketch; preview touched the same set; `post_verify.is_valid` true. |
| TC-05-13 | High | FAIL (test-case defect, visual only) | FAIL (test-case defect) | tc-05-13-after.png | Data checks pass. Golden box opens in TOP view, so only 2 edge lengths show, not 3. Show All not run; previews used `render: off`. |
| TC-08-06 | Critical | PASS | PASS | tc-08-06-before.png, tc-08-06-after.png | Both fingerprint forms give `matches_pre_op` true; images equal. |
| TC-08-21 | Critical | PASS (open-transaction leg NOT RUN) | PASS with 1 leg NOT RUN | tc-08-21-before.png, tc-08-21-after.png | `view_fit_viewport` refused on an empty doc (`view_fit.nothing_to_frame`). |
| TC-20-01 | High | PASS | PASS | tc-20-01-before.png, tc-20-01-after.png | |
| S14-2-LINK | n/a | PASS | PASS | s142-before.png, s142-moved.png, s142-after-undo.png | Verifier inspected all three: before = after-undo by eye; moved shows the link box shifted to -Y. Verifier re-ran `verify_state` (BaseLink in tree) on its own document: `satisfied`. |
| S14-2-ARRAY | n/a | FAIL (product defect) | Array/RT-1 Thens PASS; last Then FAIL, cause pre-existing (D2), not Story 14.2 | s142-array-before.png, s142-array-after.png | See below. |

## PNG descriptions (runner; verifier re-read the starred ones)
- tc-02-14-after.png*: two grey cubes in iso view; tree shows the document and a collapsed `OuterPart`.
- tc-02-14-expanded.png, tc-02-14-expanded2.png: same view, `OuterPart` still collapsed (second has the root selected).
- tc-05-04-after.png: tall grey prism, one vertical edge rounded; Start Part panel covers top right; tree has `Body`.
- tc-05-13-after.png: TOP view of a grey 10x20 rectangle; tree has `box-10-20-30` and `tc-05-13-box-copy`.
- tc-08-06-before.png / -after.png: flat tan 20x20 sketch face in iso view; after equal to before, redo active.
- tc-08-21-before.png / -after.png: empty viewport, tree only `UndoProbe`; after: redo active.
- tc-20-01-before.png: grey slab in view. tc-20-01-after.png: slab shifted +X, clipped at the window edge.
- s142-before.png*: `Base` upper-left, `BaseLink` lower-right on the X offset.
- s142-moved.png*: link box now lower-left of `Base` (moved to -Y).
- s142-after-undo.png*: same as s142-before.png.
- s142-array-before.png*: three cubes fanned around a dashed axis; tree `Base` (hidden), `Axis`, `Array`.
- s142-array-after.png*: three cubes in a clearly different arrangement, axis now vertical.

## S14-2-ARRAY analysis (verifier)
Runner raw output, last Then: `value_repr: "False"`, `fingerprint_before 6f71be46…`, `fingerprint_after 04135b49…`, `changed: []`. The earlier Thens passed: the axis turn gave `567ebcb3… → 6f71be46…` with `changed` listing `Array`.
Verifier repeated the case on `verify142b_array` and `verify142b_array3` with a per-entry probe:
- `Array` entry is equal in cached and fresh passes (`50734edb`, com [0,0,5]). RT-1 is fixed.
- Only the plain `Base` box differs: `e7bedae4` (plain `isEqual` cache, first computed before the array existed) vs `0440e789` fresh.
- The base-commit module (37f81816 `fingerprint.py`, loaded in the same GUI process and called at the same steps) gives the same cached digest `6f71be467379` and the same `Base` `e7bedae4`, fresh `04135b4967a3`. So this is pre-existing behaviour of the plain-object cache (verify report D2), not Story 14.2.
- The brief's last Then (cached digest == fresh digest) was too strict for that pre-existing behaviour: a brief defect for Story 14.2 grading.

## Other runner findings
- `document_undo` reported `undo_count: 2` after one undo (S14-2-LINK, TC-20-01): not graded, not checked further (no case asserts it).
- TC-08-06: `expect_fingerprint: 42` reached the product as the string '42' and was refused (`expect_fingerprint digest must be 64 lowercase hex characters, got '42'`); the test case accepts either refusal.

## End state
`fcb-freecad status` shows a FreeCAD pid; `document_list` returns `documents: []`.
