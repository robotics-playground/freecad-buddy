---
title: 'Reality Review — Spine update 2026-12-09'
date: '2026-12-09'
scope: 'ARCHITECTURE-SPINE.md, 2026-12-09 changes only: AD-4, AD-5, AD-6, AD-11 + Stack, AD-24, AD-27, AD-36, AD-37, AD-38, Deferred rows'
rule: 'Each committed technology claim must be confirmed against the web, the project code, or the FreeCAD source / installed build'
---

# Reality Review — Spine update 2026-12-09

## Verdict

**Needs fixes before final.** Most claims hold. AD-38 has two wrong technical claims (freeze
detector and "no Python freeze flag") and two unhandled behaviours (frozen `App::Link`, frozen
objects emit no change signals, which breaks AD-37). AD-6 link cache key is incomplete. AD-11
has a conda-forge version-ordering hazard and a wrong migration example.

## Evidence base

| Source | What |
|--------|------|
| FreeCAD source | `docs/references/FreeCAD`, shallow clone at `weekly-2026.12.09` (`4fc66f7b`, 2026-12-08). Tags `26.3` and `1.1.4` read from `raw.githubusercontent.com/FreeCAD/FreeCAD/<tag>/...` |
| Installed build | `/Applications/FreeCAD.app`, `freecadcmd` reports `FreeCAD 26.3.0, Libs: 26.3.0R20261203`, Python 3.13.18. All probes ran with `FREECAD_USER_HOME=$(mktemp -d)` on throwaway documents in the session scratchpad. No user file opened |
| Project code | `pyproject.toml:16` `"mcp>=1.28,<2"`; installed `mcp-1.28.1`; `src/freecad_buddy/hosts/gui_external/entry.py`; `src/freecad_buddy/hosts/tool_catalog.py`; `.github/workflows/ci.yml`, `canary.yml` |
| conda-forge | `https://api.anaconda.org/package/conda-forge/freecad` (queried 2026-12-09) |
| GitHub | `gh release view 26.3 -R FreeCAD/FreeCAD`, `gh release list` |
| Web | MCP spec 2025-11-25 progress page; `https://code.claude.com/docs/en/mcp`; PyPI `mcp` JSON |

## Findings

Verdict values: **confirmed**, **wrong**, **unverified**. Severity: H = blocks the AD as
written, M = AD needs a correction, L = wording or follow-up.

### F1 (H) — AD-38: "FreeCAD 26.3 exposes no freeze flag to Python" — wrong

- **Claim:** "FreeCAD 26.3 exposes no freeze flag to Python, so one shim probe detects it".
- **Check:** `src/App/DocumentObject.cpp:315-316` (main; tag `26.3` line 319):
  `if (isFreezed()){ return "Freezed"; }` inside `getStatusString()`.
  `src/App/DocumentObject.pyi:159` exposes `def getStatusString(self) -> str`.
  Probe on 26.3 (object loaded from a file with `Freeze="1"`):
  `STATUS frozen Freezed Freezed box Valid`.
  `obj.State` does not list freeze (`DocumentObjectPyImp.cpp:216-253`), and no `freeze`/`isFreezed`
  binding exists.
- **Verdict:** wrong. Python has a direct flag: `obj.getStatusString() == "Freezed"`.
  Limit: `getStatusString()` returns the error text first when the object is in error
  (`DocumentObject.cpp:311-314`), so a frozen object in error reads as the error.
- **Fix:** shim probe = `getStatusString() == "Freezed"`. State the error-precedence limit. Drop
  the "every property ReadOnly" probe (F2).

### F2 (H) — AD-38: "frozen when every property is ReadOnly" — wrong after reopen

- **Claim:** "an object is frozen when every property is `ReadOnly`, which
  `DocumentObject::freeze()` sets".
- **Check:** `freeze()` does set ReadOnly in a live session (`DocumentObject.cpp:224-238`). On load,
  `Document.cpp:1687-1690` calls `obj->freeze()` right after `addObject`, before the object's
  properties are restored. Probe on 26.3, file with `Freeze="1"` on a `Part::Feature` and an
  `App::Link`, reopened:
  `frozen RO 2 / 8` (only `Shape`, `ShapeMaterial`), `link RO 0 / 26`, while
  `getStatusString()` = `Freezed` for both.
  Also a false positive: an object whose properties were all ReadOnly before is reported frozen.
- **Verdict:** wrong. After save and reopen — the persistence the AD relies on — the probe
  reports a frozen object as not frozen. That is the "silent stale geometry" AD-38 prevents.
- **Fix:** use F1's probe. If a second signal is wanted, it must not be ReadOnly status.

### F3 (H) — AD-38 × AD-37: frozen objects emit no change signals — not handled

- **Claim (AD-37):** freshness comes from "a per-document change counter kept by an App
  document observer".
- **Check:** `DocumentObject::onBeforeChange/onEarlyChange/onChanged` return early when
  `isFreezed() && prop != &Visibility` (`DocumentObject.cpp:1037, 1121, 1150`). Probe on 26.3,
  observer with `slotChangedObject` added, then on a frozen `Part::Feature`:
  `events after frozen Placement set: []`, `events after frozen Label set: []`, while the shape
  did move (`shape xmin 5.0` after `Placement.x = 7`, radius 2). Unfrozen object: events fire.
  ReadOnly does not block Python writes (`set Placement on frozen ok`).
- **Verdict:** wrong as a combined design. A `script_exec` (or a typed tool) that edits a frozen
  object leaves the counter unchanged, so AD-37 serves a stale answer with no
  `stale_possible` flag.
- **Fix:** AD-37 must also bump the counter from a second source: the bridge increments it after
  every mutation it commits (bracket end), in addition to the observer. Or AD-38 refuses edits to
  frozen objects in typed tools and AD-37 states the `script_exec` gap.

### F4 (M) — AD-38: frozen `App::Link` still follows its source

- **Claim:** "A frozen object is never recomputed ... its shape can be out of date".
- **Check:** `mustRecompute()` returns false under `ObjectStatus::Freeze`
  (`DocumentObject.cpp:280-283`; tag `26.3` line 282) — confirmed. But a link shape is built on
  read. Probe: frozen link to a box, box `Length` 20 → 50, recompute:
  `link xlen before/after box change 20.0 50.0`.
- **Verdict:** mustRecompute part confirmed; the stale-shape consequence is wrong for
  `App::Link`. Freezing a link saves no compute and does not hold its geometry.
- **Fix:** AD-38 states that freeze has no effect on `App::Link` shape; `feature_freeze` refuses
  or warns on a link. The frozen-object warning in `verify_*`/`export_*` does not apply to links.

### F5 (M) — AD-38: `Std_ToggleFreeze` is a selection toggle that opens its own transaction

- **Claim:** "`feature_freeze` and `feature_unfreeze` drive FreeCAD's own `Std_ToggleFreeze` on
  the named objects".
- **Check:** `src/Gui/CommandFeat.cpp:207-226`:
  `Gui::Selection().getCompleteSelection()` → `Command::openCommand("Toggle freeze")` → per object
  `if (obj->isFreezed()) obj->unfreeze(); else obj->freeze();` → `commitCommand()`.
  No Python `freeze()` binding exists (`DocumentObject.pyi` lists none), so the command is the
  only route — confirmed.
- **Verdict:** confirmed that the command exists (main and 26.3 GUI). Unhandled facts:
  (a) it toggles, so "freeze" on an already-frozen object unfreezes it; (b) it acts on the GUI
  selection, so the tool must replace the operator's selection; (c) it opens its own
  transaction, which AD-5 itself says commits any open bridge transaction; (d) `unfreeze()` only
  touches the object (`touch(noRecompute)`, `DocumentObject.cpp:246-260`) — the rebuild happens on
  the next `recompute()`, not in the command. Whether `document_undo` reverts a freeze is
  **unverified**: freeze changes status bits, not property values.
- **Fix:** AD-38 rule: filter the named objects by current state (F1 probe) before the toggle,
  save and restore the selection, run outside the AD-5 transaction (or state the undo split),
  and call `recompute()` after unfreeze. Probe undo of a freeze in the GUI before committing.

### F6 (L) — AD-38: `Freeze="1"` persistence and mustRecompute — confirmed (new in 26.3)

- **Check:** `Document.cpp:1451-1453` writes `Freeze="1"`; `:1687-1690` reads it. Probe:
  saveAs of a doc with 2 frozen objects → `Freeze persisted count 2`. Tag `1.1.4`
  `Document.cpp` has no `Freeze=` line; tag `26.3` has it at line 1455.
- **Verdict:** confirmed for 26.3. Freeze persistence does not exist in 1.1.4, which is consistent
  with AD-11 dropping 1.1.

### F7 (M) — AD-6: link cache key "placement and scale" is incomplete

- **Claim:** reuse "an `App::Link` entry while its linked object's entry and its own placement and
  scale are unchanged, because a link's `Shape` getter returns a new shape on every read".
- **Check:** probe on 26.3: two reads of `link.Shape` → `isSame False isEqual False hash False`;
  box: `isSame True isEqual True` — the cause is confirmed. Then, with `Placement` and
  `ScaleVector` unchanged: `ElementCount=3` → volume 1000 → 3000, 1 → 3 solids;
  `LinkedObject=(box,["Face1"])` → volume 0; relink to a cylinder → 125.664.
- **Verdict:** cause confirmed; key wrong. Link shape also depends on `ElementCount`,
  `PlacementList`, `ScaleList`, `VisibilityList`, `LinkTransform`, the linked sub-element list and
  the identity of the linked object (not only its entry content). The research test (1a) moved
  only the link placement.
- **Fix:** key the link entry on: linked object name + its entry digest, sub-element list,
  `Placement`, `LinkPlacement`, `LinkTransform`, `ScaleVector`, `ElementCount`, `PlacementList`,
  `ScaleList`, `VisibilityList`. Or state "any link property unchanged" and key on all of them.

### F8 (L) — AD-5: `SaveBinaryBrep` / `CompressionLevel` around `saveCopy` — confirmed

- **Check:** `Document::saveToFile` reads both on every call from
  `User parameter:BaseApp/Preferences/Document`: `GetInt("CompressionLevel", 7)` (`Document.cpp:1971`,
  clamped 0–9) and `GetBool("SaveBinaryBrep", false)` (`:2041`); `saveCopy` uses `saveToFile`
  (`:1908`). Same lines in tag `26.3` (`:1974`, `:2044`). Probe: default `saveCopy` →
  `Box.Shape.brp`; after `SetBool("SaveBinaryBrep", True)`, `SetInt("CompressionLevel", 1)` →
  `Box.Shape.bin`; after removing the keys → `.brp` again; `doc.FileName` stays `''`. The binary
  snapshot reopens with valid shapes (`('Box', 1000.0, True) ...`).
- **Verdict:** confirmed. Note: both keys are absent in a fresh profile
  (`exists? False False`). "Restored after" must remove a key that was absent (`RemBool`/`RemInt`),
  not write the default, or the operator's profile changes.
- **Fix:** add "a key absent before stays absent after" to the AD-5 rule.

### F9 (L) — AD-5 / AD-36: `recompute: false`, unverified set, `document_recompute`, batch — design only

- **Check:** today `recompute` is a parameter of `script_exec` only (`tool_catalog.py`, 2 matches
  of `"recompute"`). These are new design items, no external technology claim.
- **Verdict:** n/a (no reality claim). No issue.

### F10 (M) — AD-11 / Stack: conda-forge builds and AppImage — confirmed; version ordering hazard

- **Claim:** "conda-forge `freecad` 26.3 builds for Python 3.11–3.14 on every platform, and the
  26.3 release ships `FreeCAD_26.3-Linux-x86_64.AppImage`".
- **Check:** anaconda API: version `26.3`, label `main`, uploaded 2026-12-06, 40 files;
  `python_abi` 3.11, 3.12, 3.13, 3.14 for each of `linux-64`, `linux-aarch64`, `osx-64`,
  `osx-arm64`, `win-64`. `gh release view 26.3`: published 2026-12-03, asset
  `FreeCAD_26.3-Linux-x86_64.AppImage` present.
- **Verdict:** confirmed. **Hazard:** the API's `latest_version` is `2026.09.16` — a dev build on
  label `main` (uploaded 2026-09-23) whose version sorts above `26.3`. A loose spec such as
  `freecad>=26.3` or "latest available" resolves to that September dev build, which predates
  26.3. No dev build was uploaded after 2026-09-23.
- **Fix:** Stack row: CI pins `freecad=26.3` (conda fuzzy match = 26.3.*), never a lower bound.
  Say why: conda-forge carries calendar-versioned dev builds on `main`.

### F11 (M) — Stack / AD-11: canary "conda-forge if published" now tests an old build

- **Claim:** canary on "the next FreeCAD development line, weekly builds (conda-forge if
  published, else weekly AppImage)".
- **Check:** `.github/workflows/canary.yml:29` spec `freecad>=2026`. On conda-forge that resolves
  to `2026.09.16`, older than the supported 26.3. GitHub weekly releases continue:
  `weekly-2026.12.09` ships `FreeCAD_weekly-2026.12.09-Linux-x86_64.AppImage`.
- **Verdict:** wrong in effect. conda-forge no longer publishes weekly builds, so the canary
  runs a pre-26.3 snapshot, not the next development line.
- **Fix:** spine says the canary uses the GitHub weekly AppImage (conda-forge dev builds stopped
  2026-09-23). Track the `canary.yml` change as follow-up.

### F12 (M) — AD-11: Midplane → SideType example — wrong

- **Claim:** "A file saved by 26.3 may not load in 1.1, because 26.3 migrates properties on open
  (for example `Midplane` to `SideType`)".
- **Check:** tag `1.1.4` `src/Mod/PartDesign/App/FeatureExtrude.cpp` already has `SideType`
  (11 matches) and the Midplane deprecation path (`:135-151`, `:1007-1008`). Tag `26.3` reworks
  the same path (`:155-166`, `:1081-1087`). Installed 26.3: a new Pad has both `SideType` and
  `Midplane`.
- **Verdict:** example wrong — 1.1.4 already reads `SideType`. The general claim (26.3 files may
  not load correctly in 1.1) is plausible but **unverified**; one verified case is `Freeze="1"`,
  which 1.1.4 ignores (F6), so a frozen object comes back unfrozen.
- **Fix:** replace the example with "no forward compatibility is tested; for example 1.1 ignores
  the `Freeze` attribute". Or drop the sentence's cause and keep "is not supported".

### F13 (L) — AD-11: `FineGrainedRecompute` default true — confirmed

- **Check:** `src/App/Application.cpp:810-816`: group
  `User parameter:BaseApp/Preferences/General`, `GetBool("FineGrainedRecompute", true)`. Key absent
  in a fresh 26.3 profile, so the default applies. No Python accessor
  (`dir(App)` has none).
- **Verdict:** confirmed. Note the parameter handle is `static` (`:811`), but the bool is read on
  every call, so a runtime change applies.

### F14 (L) — AD-11 / Stack: project code still on 1.1.x — expected drift

- **Check:** `.github/workflows/ci.yml:86` `{ freecad: "1.1.3", python: "3.11" }`, `:191`
  `freecad=1.1.3`; `tests/close-loop/docker/bin/fcb-freecad:2` "Run FreeCAD 1.1.4"; `CLAUDE.md`
  section 9 names FreeCAD 1.1.4 for UAT.
- **Verdict:** confirmed as drift between the new AD-11 and the repo. Not a spine error.
- **Fix:** track CI pin, container image, and `CLAUDE.md` UAT text as follow-up work.

### F15 (L) — AD-27: MCP progress notifications — confirmed, two notes

- **Claim:** proxy sends `notifications/progress` every 5 s when the client sent a `progressToken`.
- **Check:** MCP spec 2025-11-25 (progress page): token in `params._meta.progressToken`;
  notification params `progressToken`, `progress`, optional `total`, `message`; "The `progress`
  value **MUST** increase with each notification". SDK 1.28.1:
  `ServerSession.send_progress_notification(progress_token, progress, total, message, related_request_id)`
  (`mcp/server/session.py:462`), `RequestContext.meta` (`mcp/shared/context.py:22`),
  `LATEST_PROTOCOL_VERSION = "2025-11-25"`. Proxy: `StreamableHTTPSessionManager(app=server)`
  (`entry.py:110`, `json_response` default False → SSE, so notifications can stream) and dispatch
  in `anyio.to_thread.run_sync` (`entry.py:65`), so the event loop is free to send progress. Claude
  Code sends a token (research E6, observed `{"progressToken": 4, ...}`).
- **Verdict:** confirmed. Notes: (a) `progress` must be total elapsed seconds across the
  queued → running change, never reset per phase; (b) Claude Code docs say the idle window
  defaults to five minutes for HTTP servers and the per-server `timeout` "is a hard wall-clock
  limit ... progress notifications from the server don't extend it"; the research recorded a
  30 s abort. The 5 s interval is safe either way, but the 30 s figure in the memlog is not the
  documented default.
- **Fix:** add "`progress` is cumulative elapsed seconds" to AD-27.

### F16 (L) — AD-37: `readOnlyHint` — confirmed; side effects not stated

- **Check:** SDK `mcp/types.py:1247` `class ToolAnnotations`, `:1262` `readOnlyHint`, `:1329`
  `Tool.annotations`. No tool sets annotations today (grep of `hosts/gui_external`,
  `adapters/mcp_server.py`, `hosts/tool_catalog.py`). Claude Code docs: "`readOnlyHint`: the tool
  changes nothing. Claude Code also runs the tool's calls in parallel with other read-only calls",
  and such a tool may be repeated once on a new connection.
- **Verdict:** confirmed. Unverified: that every "read tool" changes nothing —
  `query_screenshot` writes a file and may move the camera (AD-31 records `camera_before`). Also,
  parallel `verify_*`/`query_screenshot` calls still queue on the FreeCAD main thread and can hit
  the 60 s queue limit (`bridge.busy`).
- **Fix:** list the annotated tools by name, and check `query_screenshot` before it gets the hint.

### F17 (L) — AD-37: document observer and GIL — confirmed

- **Check:** `App.addDocumentObserver` works in `freecadcmd` 26.3 (`observer count 3` for one
  property set). Research E5 measured an in-FreeCAD Python thread frozen 22–29 s during a
  recompute. The AD's "no answer → busy → serve stale" path covers that case.
- **Verdict:** confirmed, apart from F3. Unverified: the observer slots needed for undo, redo,
  object create and delete; name them in the design doc.

### F18 (L) — Deferred row: `PythonCommand::isActive` in `src/Gui/Command.cpp` — confirmed

- **Check:** main `src/Gui/Command.cpp:1560-1563` and tag `26.3` `:1560-1563`:
  `bool PythonCommand::isActive() { try { Base::PyGILStateLocker lock; ...`. Tag `1.1.4` has the
  same at `:1463-1466`. The main-thread stack (`_updateActions -> PythonCommand::isActive ->
  take_gil`) comes from the research `sample` runs; not re-run here.
- **Verdict:** confirmed (source); stack evidence taken from the research.

### F19 (L) — AD-4: `script_exec` `timeout_s` — design; current value confirmed

- **Check:** `SCRIPT_EXEC_SPEC` has `timeout_s=30.0` (`tool_catalog.py:1579`). `INVALID_INPUT` is
  an existing status. `FREECAD_BUDDY_SCRIPT_EXEC_MAX_TIMEOUT` and the preference are new.
- **Verdict:** n/a (design). Notes: the preference key is unnamed, unlike `ScriptExec`; the 120 s
  default equals Claude Code's auto-background threshold ("still running after two minutes moves
  to a background task").
- **Fix:** name the preference key.

### F20 (L) — AD-24, AD-36 — no external technology claim

- **Verdict:** n/a. AD-24 sets the budget from a future measurement; AD-36 is internal design.

### F21 (L) — Stack row MCP SDK (not changed, context only)

- **Check:** PyPI `mcp` latest `2.3.0`; latest 1.x `1.30.0`. Installed `1.28.1` has every API
  AD-27 and AD-37 need.
- **Verdict:** confirmed that `<2` still matters (v2 is out) and that 1.x covers the new ADs.

## Summary table

| # | AD | Verdict | Severity |
|---|----|---------|----------|
| F1 | AD-38 no Python freeze flag | wrong | H |
| F2 | AD-38 ReadOnly probe | wrong | H |
| F3 | AD-37 × AD-38 frozen edits not observed | wrong (combined) | H |
| F4 | AD-38 frozen link | wrong consequence | M |
| F5 | AD-38 Std_ToggleFreeze mechanics | confirmed, gaps | M |
| F6 | AD-38 Freeze persistence | confirmed | L |
| F7 | AD-6 link cache key | key wrong | M |
| F8 | AD-5 snapshot params | confirmed | L |
| F9 | AD-5/AD-36 design items | n/a | L |
| F10 | AD-11 conda-forge / AppImage | confirmed + hazard | M |
| F11 | Stack canary | wrong in effect | M |
| F12 | AD-11 Midplane example | wrong | M |
| F13 | AD-11 FineGrainedRecompute | confirmed | L |
| F14 | CI / container on 1.1 | drift | L |
| F15 | AD-27 progress | confirmed | L |
| F16 | AD-37 readOnlyHint | confirmed | L |
| F17 | AD-37 observer / GIL | confirmed | L |
| F18 | Deferred isActive | confirmed | L |
| F19 | AD-4 timeout_s | n/a | L |
| F20 | AD-24, AD-36 | n/a | L |
| F21 | MCP SDK pin | confirmed | L |

## Not verified

- GUI behaviour of `Std_ToggleFreeze` (selection handling, undo) — needs a GUI run in the
  `fcb-desktop` container after it moves to 26.3.
- Main-thread stack during async recompute — taken from the research, not re-sampled.
- Linux 26.3 behaviour: all probes ran on the macOS 26.3 build.
