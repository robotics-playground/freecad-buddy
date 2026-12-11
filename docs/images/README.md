# README images

| File | Shows | Made by |
| --- | --- | --- |
| `architecture.svg` | How an agent reaches the FreeCAD document | `render_diagrams.py` |
| `checked-change.svg` | The steps of one checked change, and its rollback | `render_diagrams.py` |
| `speed-before-after.svg` | Call time before and after Epic 14 | hand-written chart |
| `hero.png` | README banner | generated image |

Regenerate the diagrams after you edit the script (never edit the SVG by hand):

```bash
uv run python docs/images/render_diagrams.py
```

Colour code of the diagrams:

| Role | Fill | Stroke |
| --- | --- | --- |
| What this project builds | `#E3F2FD` | `#1565C0`, 2px |
| External system | `#F2F4F7` | `#37474F`, 1.6px |
| A wait | `#FFFFFF` | `#B0BEC5`, dashed `5 4` |
| An exit branch (refused, rolled back) | `#F2F4F7` | `#D8DDE5`, dashed |
