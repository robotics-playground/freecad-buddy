# UAT r3 brief: Story 14.8 `document_batch` after the redesign (decisions 45, 46)

Head 18e8128e. Run folder (host): `tests/uat/run/2026-12-11-s14-8-uat-r3/`. Container path of the same
folder: `/repo/tests/uat/run/2026-12-11-s14-8-uat-r3/`. Write every screenshot there.

Tools: MCP `freecad-buddy-docker` (bridge calls) and MCP `cua-driver-docker` (GUI). FreeCAD 26.3 runs in
the `fcb-desktop` container and is already started; no document is open. Never use `cua-vm`, host
`freecad-buddy` or host `cua-computer-use`. Do not start, stop or restart FreeCAD or the container.

Screenshot: `cua-driver-docker` `list_apps`/`list_windows` to find the FreeCAD pid and main window, then
`get_window_state {pid, window_id, screenshot_out_file: "/repo/tests/uat/run/2026-12-11-s14-8-uat-r3/<name>.png"}`.
Read each PNG on the host path and write one line of what you see.
`verify_state`: any status other than `satisfied` is FAIL for that check (`unknown` is not a pass).
A tree item inside a collapsed Body is not visible: expand the Body first (background click on the
expander; if a fresh screenshot shows it did not expand, one foreground pixel click on the expander is
allowed). Call `view_fit_viewport` after each build so the model is in view.

Grade each TC PASS or FAIL. Return per TC the numbered checks with the actual value, PASS/FAIL, and the
screenshot names with your one-line description. Also write them to `REPORT.md` in the run folder if the
harness lets you. On a FAIL, do not clean up that TC's document; go on with the next TC in a new document.

Fixture scripts below are setup only (not under test). Pass them to `script_exec` exactly as written.

## Test plant (TC-B and TC-D only)

It stands in for FreeCAD rewriting a reference at a recompute. Install it once with `script_exec`
(`recompute: false`) on any open document:
```python
# UAT test plant: one-shot observer that drops one sub-element of an owner's reference after a recompute
class _UatDropPlant:
    def __init__(self):
        self.armed = None
        self.fired = []
    def slotRecomputedDocument(self, d):
        if self.armed is None or d.Name != self.armed[0]:
            return
        doc_name, owner, prop = self.armed
        self.armed = None
        o = d.getObject(owner)
        if prop == "ExternalGeometry":
            before = list(o.ExternalGeometry[0][1])
            o.delExternal(len(before) - 1)
            after = list(o.ExternalGeometry[0][1])
        else:
            target, subs = o.Base
            before = list(subs)
            o.Base = (target, list(subs)[:1])
            after = list(o.Base[1])
        self.fired.append((doc_name, owner, before, after))
if getattr(App, "_uat_plant", None) is None:
    App._uat_plant = _UatDropPlant()
    App.addDocumentObserver(App._uat_plant)
result = "installed"
```
Arm it (`script_exec`, `recompute: false`, on the TC's document), with OWNER and PROP from the TC:
```python
# UAT test plant: arm
App._uat_plant.armed = (doc.Name, "<OWNER>", "<PROP>")
result = App._uat_plant.armed
```
Remove it at the end of the run (`script_exec`, `recompute: false`):
```python
# UAT test plant: remove
App.removeDocumentObserver(App._uat_plant)
del App._uat_plant
result = hasattr(App, "_uat_plant")
```

## Disk payload (used by TC-B, TC-C, TC-D)

`DISK_SCRIPT` (adds Body2 with a fully constrained circle sketch `Disk`, r 3 at x 50):
```python
# fixture: Body2 with Disk sketch
import Sketcher
V = App.Vector
body2 = doc.addObject('PartDesign::Body', 'Body2')
d = body2.newObject('Sketcher::SketchObject', 'Disk'); d.AttachmentSupport = [([o for o in body2.Origin.OriginFeatures if o.Role == 'XY_Plane'][0], '')]; d.MapMode = 'FlatFace'
d.addGeometry(Part.Circle(V(50,0,0), V(0,0,1), 3))
d.addConstraint(Sketcher.Constraint('DistanceX', -1, 1, 0, 3, 50)); d.addConstraint(Sketcher.Constraint('DistanceY', -1, 1, 0, 3, 0)); d.addConstraint(Sketcher.Constraint('Radius', 0, 3))
doc.recompute()
result = d.solve()
```
`P2_STEP` = `{"tool": "feature_pad", "params": {"body": "Body2", "profile": "Disk", "name": "P2", "length": {"value": 5, "unit": "mm"}}}`

## TC-A (P0) normal 4-step batch is one undo step

1. `document_create {label: "uatA3"}`.
2. `document_batch` steps:
```json
[{"tool": "feature_body_create", "params": {"name": "Body"}}, {"tool": "sketch_create", "params": {"name": "Profile", "plane": "XY", "body": "Body"}}, {"tool": "sketch_add_geometry", "params": {"sketch": "Profile", "geometry": [{"kind": "line_segment", "start": [0, 0], "end": [16, 0]}, {"kind": "line_segment", "start": [16, 0], "end": [16, 8]}, {"kind": "line_segment", "start": [16, 8], "end": [0, 8]}, {"kind": "line_segment", "start": [0, 8], "end": [0, 0]}], "constraints": [{"type": "Coincident", "first": 0, "first_pos": 2, "second": 1, "second_pos": 1}, {"type": "Coincident", "first": 1, "first_pos": 2, "second": 2, "second_pos": 1}, {"type": "Coincident", "first": 2, "first_pos": 2, "second": 3, "second_pos": 1}, {"type": "Coincident", "first": 3, "first_pos": 2, "second": 0, "second_pos": 1}, {"type": "Horizontal", "first": 0}, {"type": "Horizontal", "first": 2}, {"type": "Vertical", "first": 1}, {"type": "Vertical", "first": 3}, {"type": "Coincident", "first": 0, "first_pos": 1, "second": -1, "second_pos": 1}, {"type": "DistanceX", "first": 0, "first_pos": 1, "second": 0, "second_pos": 2, "value": {"value": 16, "unit": "mm"}}, {"type": "DistanceY", "first": 1, "first_pos": 1, "second": 1, "second_pos": 2, "value": {"value": 8, "unit": "mm"}}]}}, {"tool": "feature_pad", "params": {"body": "Body", "profile": "Profile", "name": "Pad", "length": {"value": 10, "unit": "mm"}}}]
```
   Expect `OK`, `failed_step` null, `undo_steps` 1, 4 entries in `steps` each with a `post_verify` block
   (`passed` true), `states.Pad.shape_summary.volume` 1280. Keep `mutation.fingerprint_before.digest`.
3. `view_fit_viewport`. Screenshot `A1-batch.png`: one 16 x 8 x 10 block. Expand Body; `verify_state`
   tree item label contains `Pad`: satisfied. Screenshot `A2-tree.png`.
4. `script_exec` (`recompute: false`) `result = list(doc.UndoNames)`: exactly one entry, starting `buddy: document_batch: 4 steps`.
5. `document_undo {expect_fingerprint: <fingerprint_before digest>}`: `matches_pre_op` true, `undo_count` 0.
   Screenshot `A3-undone.png`: empty view, tree shows only `uatA3`.
6. `document_close`.

## TC-B (P0) RT-1: a reference dropped by the recompute after a step is refused at that step, like the single call

1. `document_create {label: "uatB3"}`. `script_exec` (default recompute):
```python
# fixture: Profile 20x30 (constraint Width) -> Pad 10, fillet Round r2 on the two long top edges
import Sketcher
V = App.Vector
body = doc.addObject('PartDesign::Body', 'Body')
xy = [o for o in body.Origin.OriginFeatures if o.Role == 'XY_Plane'][0]
sk = body.newObject('Sketcher::SketchObject', 'Profile'); sk.AttachmentSupport = [(xy, '')]; sk.MapMode = 'FlatFace'
pts = [V(0,0,0), V(20,0,0), V(20,30,0), V(0,30,0)]
for i in range(4): sk.addGeometry(Part.LineSegment(pts[i], pts[(i+1)%4]))
for i in range(4): sk.addConstraint(Sketcher.Constraint('Coincident', i, 2, (i+1)%4, 1))
for c in [('Horizontal',0),('Horizontal',2),('Vertical',1),('Vertical',3)]: sk.addConstraint(Sketcher.Constraint(*c))
sk.addConstraint(Sketcher.Constraint('Coincident', 0, 1, -1, 1))
c = sk.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, 0, 2, 20)); sk.renameConstraint(c, 'Width')
sk.addConstraint(Sketcher.Constraint('DistanceY', 1, 1, 1, 2, 30))
pad = body.newObject('PartDesign::Pad', 'Pad'); pad.Profile = sk; pad.Length = 10
doc.recompute()
edges = [f"Edge{i}" for i, e in enumerate(pad.Shape.Edges, 1) if all(abs(v.Point.z-10)<1e-9 for v in e.Vertexes) and abs(e.Vertexes[0].Point.x-e.Vertexes[-1].Point.x)<1e-9]
f = body.newObject('PartDesign::Fillet', 'Round'); f.Base = (pad, edges); f.Radius = 2
doc.recompute()
result = (edges, round(body.Shape.Volume, 2))
```
   Expect `(['Edge7', 'Edge12'], 5948.5)`. Then `script_exec` `DISK_SCRIPT`: result 0. `view_fit_viewport`.
2. Install the plant. Arm: OWNER `Round`, PROP `Base`.
3. Control, single call: `sketch_set_datum {sketch: Profile, constraint: Width, value: {value: 24, unit: mm}}`.
   Expect `SPEC_FAILED`, text contains `Round.Base DROPPED`, `rollback_proven` `rolled_back_verified`.
4. Arm again (OWNER `Round`, PROP `Base`). Note `fingerprint` F0 = the control's `fingerprint_before.digest`.
   `document_batch` steps `[{"tool": "sketch_set_datum", "params": {"sketch": "Profile", "constraint": "Width", "value": {"value": 24, "unit": "mm"}}}, P2_STEP]`.
   Expect `SPEC_FAILED`, `failed_step` 0, NO `detail.data.suspect_steps`, `post_verify.tnp_audit.status` FLAGGED with
   a `DROPPED` finding on `Round`/`Base`, `rollback_proven` `rolled_back_verified`, `fingerprint_after.digest` == F0.
5. Probe (`script_exec`, `recompute: false`):
   `result = (doc.getObject("Round").Base[1], doc.getObject("Profile").getDatum("Width"), doc.getObject("P2"), len([f for f in App._uat_plant.fired if f[0] == doc.Name]))`.
   Expect `(['Edge7', 'Edge12'], 20.0 mm, None, 2)`.
6. Screenshot `B1-refused.png`: one 20 x 30 block with two rounded long top edges; no P2 cylinder.
   Expand Body; `verify_state` tree item label contains `Round`: satisfied. Screenshot `B2-tree.png`.
7. `document_close`.

## TC-C (P0) RT-2: a later step that spoils an earlier sweep is refused by the end re-check

1. `document_create {label: "uatC3"}`. `script_exec`:
```python
# fixture: Block 20x20x10, Prof circle r2 at OffX 21 z5 on XZ, Spine line along Y at z5
import Sketcher
V = App.Vector
body = doc.addObject('PartDesign::Body', 'Body')
pl = {o.Role: o for o in body.Origin.OriginFeatures}
sk = body.newObject('Sketcher::SketchObject', 'Base'); sk.AttachmentSupport = [(pl['XY_Plane'], '')]; sk.MapMode = 'FlatFace'
pts = [V(0,0,0), V(20,0,0), V(20,20,0), V(0,20,0)]
for i in range(4): sk.addGeometry(Part.LineSegment(pts[i], pts[(i+1)%4]))
for i in range(4): sk.addConstraint(Sketcher.Constraint('Coincident', i, 2, (i+1)%4, 1))
for c in [('Horizontal',0),('Horizontal',2),('Vertical',1),('Vertical',3)]: sk.addConstraint(Sketcher.Constraint(*c))
sk.addConstraint(Sketcher.Constraint('Coincident', 0, 1, -1, 1))
sk.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, 0, 2, 20)); sk.addConstraint(Sketcher.Constraint('DistanceY', 1, 1, 1, 2, 20))
blk = body.newObject('PartDesign::Pad', 'Block'); blk.Profile = sk; blk.Length = 10
prof = body.newObject('Sketcher::SketchObject', 'Prof'); prof.AttachmentSupport = [(pl['XZ_Plane'], '')]; prof.MapMode = 'FlatFace'
prof.addGeometry(Part.Circle(V(21,5,0), V(0,0,1), 2))
c = prof.addConstraint(Sketcher.Constraint('DistanceX', -1, 1, 0, 3, 21)); prof.renameConstraint(c, 'OffX')
prof.addConstraint(Sketcher.Constraint('DistanceY', -1, 1, 0, 3, 5)); prof.addConstraint(Sketcher.Constraint('Radius', 0, 2))
sp = body.newObject('Sketcher::SketchObject', 'Spine'); sp.AttachmentSupport = [(pl['YZ_Plane'], '')]; sp.MapMode = 'FlatFace'
sp.addGeometry(Part.LineSegment(V(0,5,0), V(20,5,0)))
sp.addConstraint(Sketcher.Constraint('Horizontal', 0))
sp.addConstraint(Sketcher.Constraint('DistanceX', -1, 1, 0, 1, 0)); sp.addConstraint(Sketcher.Constraint('DistanceY', -1, 1, 0, 1, 5))
sp.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, 0, 2, 20))
doc.recompute()
result = ([doc.getObject(n).solve() for n in ('Base', 'Prof', 'Spine')], round(body.Shape.Volume, 2))
```
   Expect `([0, 0, 0], 4000.0)`. Then `script_exec` `DISK_SCRIPT`: result 0. `view_fit_viewport`.
2. `document_batch` steps
   `[{"tool": "feature_sweep", "params": {"body": "Body", "profile": "Prof", "spine": "Spine", "name": "S"}}, P2_STEP, {"tool": "sketch_set_datum", "params": {"sketch": "Prof", "constraint": "OffX", "value": {"value": 10, "unit": "mm"}}}]`.
   Expect `RECOMPUTE_ERROR`, `detail.code` `sweep.invalid_result`, message `S added no volume (0 mm^3)`,
   `failed_step` 0, `detail.data.suspect_steps` [0, 2], `rollback_proven` `rolled_back_verified`.
3. Probe: `result = (doc.getObject("S"), doc.getObject("P2"), doc.getObject("Prof").getDatum("OffX"), round(doc.getObject("Body").Shape.Volume, 2), len(doc.UndoNames))`.
   Expect `(None, None, 21.0 mm, 4000.0, 2)`.
4. Screenshot `C1-refused.png`: the 20 x 20 x 10 block only, no swept rod, no P2 cylinder.
   Expand Body; `verify_state` tree item label contains `Block`: satisfied.
5. Control: the same batch without the third step. Expect `OK`, `undo_steps` 1, `states.S.shape_summary.volume` about 4202.19.
   `view_fit_viewport`. Screenshot `C2-control.png`: a rod along one side of the block and a small cylinder away from it. `document_close`.

## TC-D (P0) RT-4: a later sketch step on the rewritten sketch does not hide the drop

1. `document_create {label: "uatD3"}`. `script_exec`:
```python
# fixture: Sk0 20x30 (constraint Width) -> Pad0 10, Sk2 with external geometry on 3 top edges of Pad0
import Sketcher
V = App.Vector
body = doc.addObject('PartDesign::Body', 'Body')
xy = [o for o in body.Origin.OriginFeatures if o.Role == 'XY_Plane'][0]
sk = body.newObject('Sketcher::SketchObject', 'Sk0'); sk.AttachmentSupport = [(xy, '')]; sk.MapMode = 'FlatFace'
pts = [V(0,0,0), V(20,0,0), V(20,30,0), V(0,30,0)]
for i in range(4): sk.addGeometry(Part.LineSegment(pts[i], pts[(i+1)%4]))
for i in range(4): sk.addConstraint(Sketcher.Constraint('Coincident', i, 2, (i+1)%4, 1))
for c in [('Horizontal',0),('Horizontal',2),('Vertical',1),('Vertical',3)]: sk.addConstraint(Sketcher.Constraint(*c))
sk.addConstraint(Sketcher.Constraint('Coincident', 0, 1, -1, 1))
c = sk.addConstraint(Sketcher.Constraint('DistanceX', 0, 1, 0, 2, 20)); sk.renameConstraint(c, 'Width')
sk.addConstraint(Sketcher.Constraint('DistanceY', 1, 1, 1, 2, 30))
pad = body.newObject('PartDesign::Pad', 'Pad0'); pad.Profile = sk; pad.Length = 10
doc.recompute()
sk2 = body.newObject('Sketcher::SketchObject', 'Sk2'); sk2.AttachmentSupport = [(xy, '')]; sk2.MapMode = 'FlatFace'
top = [f"Edge{i}" for i, e in enumerate(pad.Shape.Edges, 1) if all(abs(v.Point.z-10)<1e-9 for v in e.Vertexes)][:3]
for e in top: sk2.addExternal('Pad0', e)
doc.recompute()
result = [(o.Name, s) for o, s in sk2.ExternalGeometry]
```
   Expect `[('Pad0', ('Edge4', 'Edge7', 'Edge10'))]`. Then `script_exec` `DISK_SCRIPT`: result 0. `view_fit_viewport`.
2. Install the plant if it is not installed. Arm: OWNER `Sk2`, PROP `ExternalGeometry`.
3. Control, single call: `sketch_set_datum {sketch: Sk0, constraint: Width, value: {value: 24, unit: mm}}`.
   Expect `SPEC_FAILED`, text contains `Sk2.ExternalGeometry DROPPED`, `rolled_back_verified`.
4. Arm again. `document_batch` steps (`ADD_POINT` is the third step):
   `[{"tool": "sketch_set_datum", "params": {"sketch": "Sk0", "constraint": "Width", "value": {"value": 24, "unit": "mm"}}}, P2_STEP, {"tool": "sketch_add_geometry", "params": {"sketch": "Sk2", "geometry": [{"kind": "point", "start": [0, 0]}], "constraints": [{"type": "Coincident", "first": 0, "first_pos": 1, "second": -1, "second_pos": 1}]}}]`.
   Expect `SPEC_FAILED`, `failed_step` 0, text contains `Sk2.ExternalGeometry DROPPED`, `rolled_back_verified`.
5. Arm again. The same batch with `recompute: false`.
   Expect `SPEC_FAILED`, `failed_step` 0, `detail.data.suspect_steps` [0, 0], text contains `Sk2.ExternalGeometry DROPPED`, `rolled_back_verified`.
6. Probe: `result = ([(o.Name, s) for o, s in doc.getObject("Sk2").ExternalGeometry], doc.getObject("Sk2").GeometryCount, doc.getObject("Sk0").getDatum("Width"), doc.getObject("P2"), len([f for f in App._uat_plant.fired if f[0] == doc.Name]))`.
   Expect `([('Pad0', ('Edge4', 'Edge7', 'Edge10'))], 0, 20.0 mm, None, 3)`.
7. Screenshot `D1-refused.png`: a plain 20 x 30 block, no P2 cylinder. Expand Body; `verify_state` tree item label contains `Sk2`: satisfied.
8. Remove the plant. `document_close`.

## TC-E (P1) RT-5 delete then create again, and a value a later step rewrites

1. `document_create {label: "uatE3"}`. `script_exec` with the TC-B fixture script. Expect `(['Edge7', 'Edge12'], 5948.5)`.
2. `document_batch` steps
   `[{"tool": "document_object_delete", "params": {"objects": ["Round"]}}, {"tool": "feature_fillet", "params": {"body": "Body", "base": "Pad", "name": "Round", "edges": [{"kind": "mapped_name", "object": "Pad", "mapped_name": "Edge4"}, {"kind": "mapped_name", "object": "Pad", "mapped_name": "Edge10"}], "radius": {"value": 2, "unit": "mm"}}}]`.
   Expect `OK`, `undo_steps` 1, `states.Round.shape_summary.volume` 5965.66, final `tnp_audit.status` CLEAN.
3. `document_batch` steps
   `[{"tool": "feature_set_parameters", "params": {"feature": "Pad", "parameters": {"Length": {"value": 5, "unit": "mm"}}}}, {"tool": "feature_set_parameters", "params": {"feature": "Pad", "parameters": {"Length": {"value": 7, "unit": "mm"}}}}]`.
   Expect `OK`, `undo_steps` 1, `states.Pad.shape_summary.bbox` [20, 30, 7].
4. `view_fit_viewport`. Screenshot `E1-final.png`: a 20 x 30 x 7 block with the two short top edges rounded.
   Expand Body; `verify_state` tree item label contains `Round`: satisfied.
5. `document_close`. `document_list`: 0 documents.
