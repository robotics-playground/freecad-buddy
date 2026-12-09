# Sprint Change Proposal — Render path: own scene (2026-12-09)

Status: **APPROVED by the user** (2026-12-09, question "Render path" -> "Own scene"). Applied by the correct-course agent. Scope: Minor (text edits only, no code). Not committed; the leader commits. Review pack: `sprint-change-proposal-2026-12-09-render-own-scene.html`.

## 1. Issue summary

Story 14.3b moves the UAT container to FreeCAD 26.3. The spine and the design say headless render uses `FreeCADGui.subgraphFromObject`. That call fails on 26.3 in the headless worker.

Evidence (builder-14-3b, `fcb-desktop` container, FreeCAD 26.3; files in `tests/uat/run/2026-12-09-s14-3b-infc/`: `probe_thread.py`, `probe_tess.py`, `full2.log`):

- `import FreeCADGui` in a console is bootstrap-only (`docs/references/FreeCAD/src/Main/FreeCADGuiPy.cpp:70-76`).
- `subgraphFromObject` exists only after `Gui::Application(true)` (`FreeCADGui.showMainWindow()`). `setupWithoutGUI()` excludes it (`src/Gui/ApplicationPy.cpp:293`).
- With a GUI app alive, FreeCAD installs main-thread hooks (`src/Gui/Application.cpp:520` `setHooks`; `src/App/Application.cpp:838-843`). A property write from a non-main thread blocks on the main thread. The headless worker's `script_exec` (thread executor) then deadlocks. The process also SIGSEGVs at teardown.

## 2. Impact

- Epics: Epic 14, story 14.3b only. No scope change.
- Architecture: spine Stack row `renderToImage` amended. New Deferred row (known issue). No AD text named `subgraphFromObject`. AD ids stable. Spine line 265 (`available()` probes via `setupWithoutGUI()`) stays true; no edit.
- Design: `design/integration-mcp-freecad.md` §3.3 and §6.
- Code: none changed here. Builder-14-3b writes the scene builder in `adapters/render_probe.py`.
- Contracts: none. Render output type and tool schema stay as they are.

## 3. Recommended approach

Direct adjustment, option "Own scene" (user approved). Headless/offscreen keeps `setupWithoutGUI()` + `SoQtOffscreenRenderer` and builds the Coin scene from the shapes: tessellated faces become `SoIndexedFaceSet`; sketch and wire edges become lines. GUI mode (live app) keeps `subgraphFromObject`. Measured: 0.49 s for a 200x200 box render, no GUI app, no deadlock, no teardown crash.

Rejected: start a GUI app in the worker (`showMainWindow()`). It deadlocks `script_exec` and crashes at teardown (evidence above).

Invariants unchanged: exactly one light; separable face tone per named camera; include/exclude semantics; multisample from the user's config; never raw pivy `SoOffscreenRenderer`.

## 4. Change proposals (OLD -> NEW)

| # | File | OLD | NEW |
| --- | --- | --- | --- |
| 1 | `ARCHITECTURE-SPINE.md:540` Stack row `renderToImage` | `` `FreeCADGui.setupWithoutGUI()` + `SoQtOffscreenRenderer` + `subgraphFromObject`; `` | `Headless/offscreen: setupWithoutGUI() + SoQtOffscreenRenderer + a Coin scene the bridge builds from the shapes ... no subgraphFromObject. GUI mode (live app): subgraphFromObject. Reason: ...` (both paths and one reason clause) |
| 2 | `ARCHITECTURE-SPINE.md` Deferred, new row before "Move the UAT container" | none | `Known issue: GUI app inside a worker` — with a GUI app alive, a non-main-thread property write blocks on the main thread; no future path may start a GUI app in the headless worker and run tool bodies on a worker thread |
| 3 | `design/integration-mcp-freecad.md` §6 include/exclude bullet | `only listed ... objects get subgraphFromObject(obj)` | adds the two sources: GUI `subgraphFromObject`, headless built from the shape; the container/datum rule applies to both |
| 4 | `design/integration-mcp-freecad.md` §6 before "Offscreen path" | none | new paragraph "Two scene sources, one renderer" with the 26.3 reason and the 0.49 s measurement |
| 5 | `design/integration-mcp-freecad.md` §6 code sketch | `root.addChild(FreeCADGui.subgraphFromObject(obj))   # transient view provider` | `root.addChild(scene_from_shape(obj.Shape))   # faces: tessellate -> SoIndexedFaceSet; edges/wires: SoIndexedLineSet` |
| 6 | `design/integration-mcp-freecad.md` §6 before "CI render leg" | none | "Measurement scope": 1.1.1 measurements stay as the rig rules; pixel baselines re-measured on 26.3 by story 14.3b |
| 7 | `design/integration-mcp-freecad.md` §3.3 blocking-semantics list | none | one bullet: the GUI-app-in-worker rule |

Reason: the spine must name the call the code makes. A builder who follows the old text hits `AttributeError` or a deadlock on 26.3.

Line 265 probe text: no change. `available()` still probes through `setupWithoutGUI()`.

## 5. Implementation handoff

Minor. Builder-14-3b builds the scene constructor and re-measures the pixel baselines on 26.3. Leader commits the text edits. Memlog entry added (`.memlog.md`, decision, 2026-12-09).

## 6. Conflicts found

None. The decision matches the user's approval. The 1.1.1 lighting measurements remain the rig rules; only the pixel baselines move.
