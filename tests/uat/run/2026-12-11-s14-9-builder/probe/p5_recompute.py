# CAP-7 raw rebuild cost: set sensor_parameters.right_fin_round_radius to VALUE and recompute,
# timed inside FreeCAD. exec() inside script_exec (recompute false) with VALUE set; sets result.
import time

fuse = doc.getObject("sherpa_core_with_deck")  # noqa: F821 - script_exec global
before = fuse.Shape.Volume
doc.getObject("sensor_parameters").right_fin_round_radius = VALUE  # noqa: F821
started = time.monotonic()
recomputed = doc.recompute()  # noqa: F821
seconds = time.monotonic() - started
result = {
    "value": VALUE,  # noqa: F821
    "seconds": round(seconds, 2),
    "recomputed_objects": recomputed,
    "fuse_status": fuse.getStatusString(),
    "fuse_state": list(fuse.State),
    "fuse_volume_before": round(before, 3),
    "fuse_volume_after": round(fuse.Shape.Volume, 3),
    "fins_volume": round(doc.getObject("core_fins").Shape.Volume, 3),  # noqa: F821
    "seat_plug": doc.getObject("seat_plug").getStatusString(),  # noqa: F821
}
