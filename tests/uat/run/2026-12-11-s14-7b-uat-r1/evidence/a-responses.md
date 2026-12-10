# Part A responses (verbatim), doc handle fcb-doc:q7L65ZXBGCTyiN-GIV_Vyw

## Step 5 feature_set_parameters Pad Length 12 recompute false
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"mutation":{"schema":"fcb.mutation/2","fingerprint_before":{"digest":"fb06758b0100a350a9f195534a1fe4ec6b4b25d8708b12bfe4bfc2062176eef2","serializer":"exportBinary"},"fingerprint_after":{"digest":"fb06758b0100a350a9f195534a1fe4ec6b4b25d8708b12bfe4bfc2062176eef2","serializer":"exportBinary"},"changed":[],"post_verify":{"recompute_clean":true,"is_valid":"not_measured","fully_constrained":"not_measured","tnp_audit":{"status":"UNSUPPORTED","element_map_version":"15.70200.5","counts":{},"findings":[]},"passed":true,"explanation":null,"deferred":true},"rolled_back":false,"rollback_proven":null,"touched":["Pad","Body"],"unverified":["Body","Pad"],"frozen":[]},"feature":"Pad","feature_state":{"schema":"fcb.feature-state/1","feature":"Pad","readable":false},"undo_steps":1},"text":"Mutation committed without a check (recompute: false); fingerprint fb06758b0100.","framing":{"fits":true,"ratio":0.95,"checked":"computed","stale_reason":null}}
```

## Step 7 export_step Fillet -> /tmp/uat147b/fillet.step
First attempt (directory /tmp/uat147b did not exist in the container; created with `docker exec -u cua fcb-desktop mkdir -p /tmp/uat147b`):
```json
{"schema":"fcb.result-envelope/1","status":"RECOMPUTE_ERROR","detail":{"code":"RECOMPUTE_ERROR","message":"Error writing to file: /tmp/uat147b/fillet.step","data":{"exception":"OCCError", "...traceback elided...":"Part.OCCError: Error writing to file: /tmp/uat147b/fillet.step","unexpected":true}},"structured_content":{},"text":""}
```
Second attempt:
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"export_id":"fcb-export:q7LZ1vHKa_9pQxwkccXtdg","path":"/tmp/uat147b/fillet.step","bytes":8313,"verified":false,"objects":["Fillet"],"warnings":[{"id":"stale.unverified","passed":false,"detail":{"message":"Pad was edited with recompute false and no close has verified it","objects":["Pad"]}}]},"text":"STEP export written -> /tmp/uat147b/fillet.step.\n\nWarning: the shape of these objects can be out of date: Pad (unverified).","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```

## Step 8 verify_shape Fillet is_valid_solid
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"subject":{"object":"Fillet"},"checks":[{"id":"assert.is_valid_solid","measured":true,"expected":true,"tolerance":null,"passed":true,"detail":{"message":"isValid=True solids=1"}}],"schema":"fcb.validation-report/1","banner":{"freecad_version":"26.3.0","element_map_version":15,"anchor_frame":{"kind":"global","ref":null,"entity":null,"origin":[0,0,0],"axes":[[1,0,0],[0,1,0],[0,0,1]],"units":"mm"}},"verdict":"OK","warnings":[{"id":"stale.unverified","passed":false,"detail":{"message":"Pad was edited with recompute false and no close has verified it","objects":["Pad"]}}]},"text":"Fillet: shape checks passed (OK).\n\nWarning: the shape of these objects can be out of date: Pad (unverified).","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```

## Step 9 query_mass_properties Fillet
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"name":"Fillet","solid":true,"volume":{"value":1593.13,"unit":"mm^3"},"area":{"value":871.42,"unit":"mm^2"},"bbox":{"xmin":{"value":0,"unit":"mm"},"xmax":{"value":20,"unit":"mm"},"ymin":{"value":0,"unit":"mm"},"ymax":{"value":10,"unit":"mm"},"zmin":{"value":0,"unit":"mm"},"zmax":{"value":8,"unit":"mm"}},"com":null,"counts":{"faces":7,"edges":15,"vertices":10,"solids":1},"is_valid":true,"warnings":[{"id":"stale.unverified","passed":false,"detail":{"message":"Pad was edited with recompute false and no close has verified it","objects":["Pad"]}}]},"text":"Fillet: volume 1593.13 mm^3 (solid), 7 faces, 15 edges.\n\nWarning: the shape of these objects can be out of date: Pad (unverified).","framing":{"fits":true,"ratio":0.95,"checked":"computed","stale_reason":null}}
```

## Step 10 verify_export_step
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"subject":{"export_id":"fcb-export:q7LZ1vHKa_9pQxwkccXtdg","path":"/tmp/uat147b/fillet.step"},"checks":[{"id":"export_step.volume","measured":1593.13,"expected":1593.13,"tolerance":{"rel":0.001},"passed":true,"detail":{"message":"|1593.13 - 1593.13| = 0.0 <= 1.59313"}},{"id":"export_step.valid","measured":true,"expected":true,"tolerance":null,"passed":true,"detail":{"message":"isValid() True"}},{"id":"export_step.topology_counts","measured":{"faces":7,"edges":15,"solids":1},"expected":{"faces":7,"edges":15,"solids":1},"tolerance":null,"passed":true,"detail":{"message":"faces 7 vs 7, edges 15 vs 15, solids 1 vs 1"}},{"id":"export_step.schema","measured":"AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF","expected":"AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF","tolerance":null,"passed":true,"detail":{"message":"FILE_SCHEMA AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF vs AP242_MANAGED_MODEL_BASED_3D_ENGINEERING_MIM_LF for AP242"}}],"format":"step","schema":"fcb.validation-report/1","banner":{"freecad_version":"26.3.0","element_map_version":15},"verdict":"OK","warnings":[{"id":"stale.unverified","passed":false,"detail":{"message":"Pad was edited with recompute false and no close has verified it","objects":["Pad"]}}]},"text":"STEP export OK -> /tmp/uat147b/fillet.step.\n\nWarning: the shape of these objects can be out of date: Pad (unverified).","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```

## Step 11 query_mass_properties LoneBox
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"name":"LoneBox","solid":true,"volume":{"value":125,"unit":"mm^3"},"area":{"value":150,"unit":"mm^2"},"bbox":{"xmin":{"value":50,"unit":"mm"},"xmax":{"value":55,"unit":"mm"},"ymin":{"value":0,"unit":"mm"},"ymax":{"value":5,"unit":"mm"},"zmin":{"value":0,"unit":"mm"},"zmax":{"value":5,"unit":"mm"}},"com":{"x":{"value":52.5,"unit":"mm"},"y":{"value":2.5,"unit":"mm"},"z":{"value":2.5,"unit":"mm"}},"counts":{"faces":6,"edges":12,"vertices":8,"solids":1},"is_valid":true},"text":"LoneBox: volume 125.0 mm^3 (solid), 6 faces, 12 edges.","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```
## Step 11 verify_shape LoneBox
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"subject":{"object":"LoneBox"},"checks":[{"id":"assert.is_valid_solid","measured":true,"expected":true,"tolerance":null,"passed":true,"detail":{"message":"isValid=True solids=1"}}],"schema":"fcb.validation-report/1","banner":{"freecad_version":"26.3.0","element_map_version":15,"anchor_frame":{"kind":"global","ref":null,"entity":null,"origin":[0,0,0],"axes":[[1,0,0],[0,1,0],[0,0,1]],"units":"mm"}},"verdict":"OK"},"text":"LoneBox: shape checks passed (OK).","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```

## Step 12 document_recompute
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"doc":"fcb-doc:q7L65ZXBGCTyiN-GIV_Vyw","name":"UAT147b","touched":0,"errors":[],"unverified":[],"frozen":[]},"text":"Recompute UAT147b: clean, 0 object(s) touched.","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```

## Step 14 verify_shape Fillet expect_bbox [20,10,12]
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"subject":{"object":"Fillet"},"checks":[{"id":"assert.expect_bbox","measured":[20,10,12],"expected":[20,10,12],"tolerance":{"abs":0.01},"passed":true,"detail":{"message":"frame extents [20.0, 10.0, 12.0]; sorted: |10.0 - 10.0| = 0.0 <= 0.01; |12.0 - 12.0| = 0.0 <= 0.01; |20.0 - 20.0| = 0.0 <= 0.01"}}],"schema":"fcb.validation-report/1","banner":{"freecad_version":"26.3.0","element_map_version":15,"anchor_frame":{"kind":"global","ref":null,"entity":null,"origin":[0,0,0],"axes":[[1,0,0],[0,1,0],[0,0,1]],"units":"mm"}},"verdict":"OK"},"text":"Fillet: shape checks passed (OK).","framing":{"fits":true,"ratio":0.95,"checked":"computed","stale_reason":null}}
```
## Step 14 query_mass_properties Fillet
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"name":"Fillet","solid":true,"volume":{"value":2389.7,"unit":"mm^3"},"area":{"value":1107.98,"unit":"mm^2"},"bbox":{"xmin":{"value":0,"unit":"mm"},"xmax":{"value":20,"unit":"mm"},"ymin":{"value":0,"unit":"mm"},"ymax":{"value":10,"unit":"mm"},"zmin":{"value":0,"unit":"mm"},"zmax":{"value":12,"unit":"mm"}},"com":null,"counts":{"faces":7,"edges":15,"vertices":10,"solids":1},"is_valid":true},"text":"Fillet: volume 2389.7 mm^3 (solid), 7 faces, 15 edges.","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```
## Step 14 export_step Fillet -> /tmp/uat147b/fillet-after.step
```json
{"schema":"fcb.result-envelope/1","status":"OK","detail":null,"structured_content":{"export_id":"fcb-export:S55er7GoAUFY0cBHPl56mA","path":"/tmp/uat147b/fillet-after.step","bytes":8324,"verified":false,"objects":["Fillet"]},"text":"STEP export written -> /tmp/uat147b/fillet-after.step.","framing":{"fits":true,"ratio":0.95,"checked":"cached","stale_reason":"served from cache; unverified key component(s): geometry"}}
```
