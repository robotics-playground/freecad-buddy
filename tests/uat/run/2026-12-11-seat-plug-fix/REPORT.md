# seat_plug null shape on FreeCAD 26.3 — root cause and fix

Document: `sherpa-pico-sensor` (built on FreeCAD 1.1, `ProgramVersion="1.1R20260928"`).
All work ran on copies in the `fcb-desktop` container: FreeCAD 26.3.0, OCC 8.0.2 (`Part.OCC_VERSION`).
Source copy: `tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd` (md5 `da75f84c…`). The real document was not opened.

## Result

| Item | Status |
| --- | --- |
| Root cause of `seat_plug` null | Found and verified |
| 5 objects that drift on recompute | Same cause; fixed |
| Fix | 1 sketch edit in `outer_channel_path` (`apply_fix.py`) |
| Same geometry at current values | Yes: all 117 shapes within 1e-6 (only the path sketch itself differs, by design) |
| Full recompute, no change | No drift, no invalid object |
| `seat_plug` valid after edits | Yes, 7 of 7 edits |
| No invalid object after edits | 5 of 7 edits. `axis_minus_x` +0.2 and +0.3 still fail in `sensor_option2` — a second, separate cause (see below). Not fixed. |

## 1. Root cause

**The 26.3 kernel (OCC 8.0.2) fails the boolean cut of `outer_channel_pattern`.** The bad solid then flows down the `merger_head` body until `seat_plug` is null.

Chain in `merger_head`: `center_channel` → `outer_channel` (SubtractivePipe) → `outer_channel_pattern` (PolarPattern, 4 × 90° about `filament_axis`) → `clip_undercut` → `merge_slot` → `merge_slot_pattern` → `seat_plug` (Revolution, Tip).

Evidence:

1. A full recompute (touch all) of the original copy reproduces the bug headless: `seat_plug: Null shape`, `seat_plug ['Touched','Invalid']`. Shapes that differ from the saved ones: `outer_channel_pattern`, `clip_undercut`, `merge_slot`, `merge_slot_pattern` (`probe/p2_touchall.log`).
2. First wrong step: recompute each feature alone, in chain order (`probe/p4_isolate.log`). `outer_channel` gives the saved shape exactly. `outer_channel_pattern`, from the same input, does not:
   - saved (1.1): valid, volume 23361.015, bbox z 123.22…181.07
   - 26.3: **invalid**, volume 23372.043, bbox z 81.39…181.07. Two torus faces are invalid (`probe/p5_tool.log`).
3. The pipe tool (`outer_channel.AddSubShape`) is the same in 1.1 and 26.3: valid, 5 faces, volume 164.369913. So the input is not the problem. The boolean is.
4. Minimal repro, no FreeCAD feature code (`probe/p7_h1.log`, `probe/p8_tool_parts.log`): plain box, cut the channel tool, then cut the same tool turned 90° about the axis. Second cut removes **0.0000** mm³ (expected 137). At 90.01° it removes 137.04. At 180° it works.
5. Why: all 4 channels meet on the filament axis. The path ends with a 0.25 mm straight "overrun" line down the axis (`path_overrun = funnel_exit_length / 2`). So every copy has the same cylinder (r 1.1 on the axis) and the same end disk. Exact 90° copies make these faces exactly coincident, with turned seams. OCC 8.0.2 fails on that case. Without the overrun line, the same cut works (`probe/p9_nooverrun.log`).
6. The overrun removes no material. It lies inside the center bore (`center_channel`, circle r 1.1, bottom at z 125.92; overrun ends at z 126.77). So the solid is the same without it.

Why only on 26.3: the 1.1 file holds a valid saved result for the same inputs; 26.3 ships OCC 8.0.2 and fails the same cut. Not checked here: the OCC version of the 1.1 build (no 1.1 in the container).

Why any VarSet edit fails: every sketch and feature in `merger_head` has an expression on `sensor_parameters`. Any VarSet change touches them all, so the whole chain recomputes and hits the bad cut. Even `right_fin_round_radius` (fins only) failed this way (`probe/p10_none_right_fin_round_radius.log`).

The 5 drifting objects: `outer_channel_pattern` is the bad cut; `clip_undercut`, `merge_slot`, `merge_slot_pattern` inherit it. `outer_channel` itself did not drift in the headless test.

## 2. The change

One sketch, `outer_channel_path`. Nothing else.

1. Remove the expression on constraint `path_overrun` (`funnel_exit_length / 2`).
2. Delete the 0.25 mm vertical overrun line (geometry 2). Its 4 constraints go with it (tangent to the lower arc, vertical, length `path_overrun`).
3. Add 1 constraint: **Horizontal** between the lower arc's center and its end point. This replaces the job of "tangent + vertical": the channel still ends going straight down. The sketch is fully constrained again.

`sensor_parameters.funnel_exit_length` stays in the VarSet; no other object uses it now.

Script: `apply_fix.py` (finds the line by the `path_overrun` constraint name, checks it is a line, checks full constraint after the change).

Variants rejected (evidence in `probe/`):

| Variant | Result |
| --- | --- |
| Overrun 0.5 mm | `merge_slot` cut fails, `seat_plug` null |
| Overrun 1.0 mm | OK at current values, fails on `axis_y` +0.2 |
| Pattern `FuzzyTolerance` | Works only at exactly 1e-4; 1e-5 and 1e-3 fail. Too fragile |
| Delete overrun line (chosen) | OK at current values and 7 of 7 edits for `merger_head` |

## 3. Proof

### 3a. Current values, fixed copy vs original copy (`proof_current.log`)

117 shapes compared (volume, bbox, solid count, 1e-6 relative). Only difference: `outer_channel_path` bbox zmin 126.77 → 127.02 (the removed line; a sketch, no solid).

| Object | Original volume | Fixed, after full recompute | Rel. diff | Solids | Valid |
| --- | --- | --- | --- | --- | --- |
| outer_channel_pattern | 23361.015135 | 23361.016411 | 5.5e-08 | 1 / 1 | yes |
| clip_undercut | 23148.121780 | 23148.122990 | 5.2e-08 | 1 / 1 | yes |
| merge_slot | 23143.020028 | 23143.021117 | 4.7e-08 | 1 / 1 | yes |
| merge_slot_pattern | 23130.481360 | 23130.482048 | 3.0e-08 | 1 / 1 | yes |
| seat_plug | 23159.135116 | 23159.135753 | 2.8e-08 | 1 / 1 | yes |
| merger_head | 23159.135116 | 23159.135753 | 2.8e-08 | 1 / 1 | yes |
| sensor_option2 | 26047.418594 | 26047.418629 | 1.4e-09 | 1 / 1 | yes |

### 3b. Full recompute with no change (`proof_current.log`)

Touch all 117 objects, recompute (45.8 s): problems `[]`, invalid shapes `[]`, drift vs loaded fixed copy `{}`.

### 3c. sensor_parameters edits on the fixed copy (`proof_edits.log`)

| Edit | Recompute s | `seat_plug` | Invalid / null objects |
| --- | --- | --- | --- |
| `axis_y` 67.21 → 67.41 | 53.6 | valid, 1 solid | none |
| `right_fin_round_radius` 0.5 → 0.7 | 42.7 | valid, 1 solid | none |
| `seat_plug_diameter` 4.6 → 4.8 | 7.6 | valid, 1 solid | none |
| `fitting_collar_gap` 1.0 → 1.1 | 6.8 | valid, 1 solid | none |
| `axis_minus_x` 19.22 → 19.32 | 55.1 | valid, 1 solid | none |
| `axis_minus_x` 19.22 → 19.02 | 44.9 | valid, 1 solid | none |
| `axis_minus_x` 19.22 → 19.42 (+0.2) | 82.3 (`probe/p10_nooverrun_axis_minus_x.log`; fixed copy: `probe/p16_thresh_0.2.log`) | valid, 1 solid | **`sensor_option2` Invalid** |
| `axis_minus_x` 19.22 → 19.52 | 54.8 | valid, 1 solid | **`sensor_option2` Invalid** |

The original copy fails `axis_minus_x` +0.2, `axis_y` +0.2 and `right_fin_round_radius` +0.2, all at `seat_plug` (`probe/p10_none_*.log`).

### 3d. Screenshot

`fit-all.png`: fixed copy open in the container GUI (FreeCAD 26.3), after `view_fit_viewport`. I inspected it: head with 5 tube holes, taper and neck sit on the sensor; fins and core below; no error marks in the tree. Document closed without saving.

## 4. Second cause, not fixed: `sensor_option2` at `axis_minus_x` ≥ +0.2

`sensor_option2` is a `Part::Fuse` of `sensor_option1_unbored` and `merger_head`. Error: `Resulting shape is invalid`.

Evidence (`probe/p13`, `p16`, `p17`, `p19`, `p20`):

- `Part::Fuse` always uses FreeCAD's automatic fuzzy value (`FCBRepAlgoAPI_BooleanOperation::setAutoFuzzy`). It has no tolerance property.
- At +0.2, the plain fuse (fuzzy 0 to 7e-5) is valid: 1 solid, 26032.18 mm³. Fuzzy 1e-4 or automatic: 2 solids, invalid.
- The failing input is `sensor_ears_and_tip_removed` (a cut of the imported mesh-like body `lh_sensor_only_body`, 8753 flat facets).
- At +0.2, 12 sensor facets sit 1.4e-4 to 4.2e-4 mm from 3 head faces: the `seat_plug` outer cylinder (r 2.3), its lead-in cone, and the head bottom plane (z 123.22). At current values there are no such near gaps.
- Mechanism: the plug moves with the axis; the sensor seat facets do not. A near-miss under the fuzzy value glues wrong faces.
- It is not caused by the fix: the overrun 1.0 variant fails the same way, and the fuse fails with the head before `seat_plug` too.

So `seat_plug` works, but moving the axis 0.2 mm off the real sensor seat makes the plug nearly touch the seat facets. `axis_minus_x` probably must match the real sensor bore anyway.

## 5. Risks

- If you later set `path_end_radius` > 0, the channel ends off the axis. The removed overrun would then have added a 0.25 mm straight exit outside the bore. That small exit is gone now. At the current value (0) nothing changes.
- The model still has near-degenerate booleans where 4 channels and 4 merge slots meet on the axis. Other edits not tested here can hit OCC 8.0.2 limits again.
- `seat_plug` is now robust for the 7 tested edits only.
- Not tested: the fixed file in FreeCAD 1.1 (only 26.3 runs in the container). The change is plain sketch geometry, so 1.1 should open it.
- Edit times are 40–85 s per recompute on this container; a typed MCP edit may still exceed a 120 s budget.

## 6. Apply to the real document

Make a backup of `sherpa-pico-sensor.FCStd` first.

Option A — FreeCAD GUI, by hand:

1. Open the document. Open sketch `outer_channel_path` (in body `merger_head`).
2. Select the short vertical line at the bottom end (0.25 mm, constraint `path_overrun`). Press Delete.
3. Select the center point of the lower arc, then the arc's end point at the axis. Apply **Horizontal** constraint.
4. Check the sketch says "Fully constrained". Close the sketch.
5. Recompute (Ctrl+R). Check no object has an error mark. Save.

Option B — FreeCAD Python console, with the document open:

```python
exec(open('/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-11-seat-plug-fix/apply_fix.py').read())
apply(App.ActiveDocument)
App.ActiveDocument.recompute()
App.ActiveDocument.save()
```

Option C — headless, writes a new file (never the input):

```bash
FCB_FIX_SRC=/path/sherpa-pico-sensor.FCStd FCB_FIX_DST=/path/sherpa-pico-sensor-fixed.FCStd freecadcmd apply_fix.py
```

## Files

| File | Content |
| --- | --- |
| `apply_fix.py` | Replayable fix |
| `sherpa-pico-sensor-fixed.FCStd` | Fixed copy (md5 `60daf63f…`, git-ignored) |
| `proof_current.py`, `.log`, `proof_current_facts.json` | Proof 3a, 3b |
| `proof_edit.py`, `proof_edits.log` | Proof 3c |
| `fit-all.png` | Screenshot |
| `probe/` | Investigation scripts and logs (`saved_facts.json` = original shapes) |

Scripts read private copies under `/tmp/sp` in the container; these copies are deleted. End state: container FreeCAD up (pid 31096), no document open.
