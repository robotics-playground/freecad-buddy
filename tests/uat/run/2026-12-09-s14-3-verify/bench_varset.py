"""Time a recompute after a VarSet change that no feature reads (CAP-4), on a private copy."""
import json, os, sys, time
import FreeCAD

TAG = os.environ["BENCH_TAG"]
OUT = "/repo/tests/uat/run/2026-12-09-s14-3-verify/result-%s.json" % TAG
grp = FreeCAD.ParamGet("User parameter:BaseApp/Preferences/General")
t0 = time.perf_counter()
doc = FreeCAD.openDocument("/repo/tests/uat/run/2026-12-09-s14-3-verify/ref-copy.FCStd")
open_s = time.perf_counter() - t0
varset = doc.getObject("sensor_parameters")
samples = []
for value in (31.0, 32.0, 33.0, 34.0):
    varset.path_max_angle = value
    t = time.perf_counter()
    count = doc.recompute()
    samples.append({"value": value, "recompute_s": round(time.perf_counter() - t, 3), "recomputed": count})
result = {
    "tag": TAG,
    "freecad": ".".join(FreeCAD.Version()[:3]),
    "fine_grained_pref": grp.GetBool("FineGrainedRecompute", True),
    "open_s": round(open_s, 3),
    "samples": samples,
}
with open(OUT, "w") as f:
    json.dump(result, f, indent=1)
print("BENCH", json.dumps(result))
