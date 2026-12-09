# Correct-course report: render path "Own scene" (2026-12-09)

Status: done. Text only. No commit, no code, no FreeCAD run.

## Files changed
- `planning-artifacts/architecture/architecture-freecad-buddy-2026-07-21/ARCHITECTURE-SPINE.md`: Stack row `renderToImage` (line 540); new Deferred row "Known issue: GUI app inside a worker".
- `.../.memlog.md`: one `decision` entry.
- `.../design/integration-mcp-freecad.md`: §3.3 bullet; §6 include/exclude bullet, "Two scene sources, one renderer" paragraph, code sketch, "Measurement scope" paragraph.
- `planning-artifacts/sprint-change-proposal-2026-12-09-render-own-scene.md` and `.html` (7 clauses; HTML parses, 0 unclosed tags, 0 placeholders).

## Checks
- `grep subgraphFromObject` in spine and design: every hit now names it as the GUI path or as the removed headless call.
- Spine line 265 (`available()` probes via `setupWithoutGUI()`): still true; no edit.
- No AD text named `subgraphFromObject`; AD ids unchanged.

## Not verified
- Not rendered in a browser (hover, localStorage). Diagram medium: ASCII in `<pre>`.
- 26.3 pixel baselines: story 14.3b owns them.
