# Run context: 2026-12-10-s14-1-uat-r1

Story 14.1 (binary BRep rollback snapshot) verifier UAT on FreeCAD 26.3 in `fcb-desktop`.
Scope: the snapshot, rollback and preview-copy scenarios only.

| Item | Value |
|------|-------|
| Branch | `feat/gui-responsiveness-14-1` |
| Code SHA | `22030256` (product code from `a77a28d2`, `5629ec40`, `3636df51`, `bc460d1b`) |
| Image | `fcb-desktop:local` id `sha256:a27ce220...`. Installed `Mod/FreeCADBuddy/freecad_buddy` equals `git archive 22030256 src/freecad_buddy`, except 3 files with formatter-only changes (AST-equal: `contracts/fingerprint.py`, `hosts/gui_addon/bootstrap.py`, `usecases/sketches.py`) |
| FreeCAD | 26.3.0 in the container |
| MCP | `freecad-buddy-docker` (`http://127.0.0.1:18765/mcp`) |
| GUI | `cua-driver-docker` |
| Lead | verifier-14-1 |

## What changed in 14.1 (watch items)

- The rollback snapshot `saveCopy` and the preview TempDoc `saveCopy` now run with `SaveBinaryBrep=true`, `CompressionLevel=1`, `SaveThumbnail=false`, set only around that call and restored after (an absent key is removed).
- So a snapshot restore (`rolled_back_via_snapshot`) now reopens a binary-BRep file. Watch for a wrong shape, an empty view, or Report View / `addon.log` messages such as `BinTools_ShapeSet::Read: File was not written with this version of the topology` (known, one per Pad; record any you see, with the scenario id).
- After every scenario that mutates, the Document preference group must hold none of the snapshot values. Check once per scenario that mutates, with `mcp script_exec { doc: <handle>, code: "import FreeCAD\ng = FreeCAD.ParamGet('User parameter:BaseApp/Preferences/Document')\nresult = (g.GetBools(), g.GetInts())" }`. Expected: `SaveBinaryBrep`, `CompressionLevel` and `SaveThumbnail` are NOT listed (the container profile never set them). Record the value in the note column; a listed key is a FAIL (product defect) of a watch item, reported as a FINDING.

## Scope (one phase, P1)

| Phase | Scenarios (file order) |
|-------|-----------|
| P1 | TC-05-01, TC-05-02, TC-05-05, TC-05-06, TC-05-07, TC-05-10, TC-05-11, TC-05-12 (file `tests/uat/testcases/TC-05-mutation-protocol-and-rollback.md`); then TC-08-01, TC-08-02, TC-08-03 (file `tests/uat/testcases/TC-08-preview-confirm-and-undo.md`) |

Both files need the host NOT in auto-approve posture: start FreeCAD with
`docker exec -u cua -e FREECAD_BUDDY_AUTO_APPROVE=0 fcb-desktop fcb-freecad start` (after `fcb-freecad stop`).
TC-08-03 has a runner file `tests/uat/scenarios/tc-08-03.json`; run it in full by hand (MCP + cua-driver) as the test case says; the scripted runner is not used in this run.

At phase end: stop FreeCAD and start it again with the default posture (`docker exec -u cua fcb-desktop fcb-freecad start`, no extra env), wait for healthz to show a pid, `document_list` shows 0 documents, no dialog open.

Evidence naming: `evidence/tc-xx-yy-<what>.<ext>`. Phase report: `phase-P1.md`.
