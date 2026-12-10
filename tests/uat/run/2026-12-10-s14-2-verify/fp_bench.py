"""Time fingerprint(doc) on the reference copy: cold, cached (n runs) and fresh (n runs).

Run in fcb-desktop under freecadcmd. FCB_SRC = a src directory (default /repo/src), FCB_DRAWER_COPY
= document copy, FCB_TIMING_OUT = JSON path, FCB_TIMING_N = samples (default 5). The copy is never saved.
"""
import json, os, statistics, sys, time
sys.path.insert(0, os.environ.get("FCB_SRC", "/repo/src"))
import FreeCAD
from freecad_buddy.usecases import fingerprint as fp_module
from freecad_buddy.usecases.fingerprint import fingerprint

n = int(os.environ.get("FCB_TIMING_N", "5"))
doc = FreeCAD.openDocument(os.environ["FCB_DRAWER_COPY"])
doc.recompute()
def timed(**kw):
    t = time.perf_counter(); r = fingerprint(doc, **kw); return time.perf_counter() - t, r
def summary(xs):
    return {"n": len(xs), "mean": statistics.fmean(xs), "median": statistics.median(xs), "min": min(xs), "max": max(xs), "samples": xs}
cold, record = timed()
cached = [timed()[0] for _ in range(n)]
digest = record["digest"]
same = all(timed()[1]["digest"] == digest for _ in range(2))
fresh = [timed(fresh=True)[0] for _ in range(n)]
links = sum(1 for o in doc.Objects if o.hasExtension("App::LinkBaseExtension"))
out = {"src": os.environ.get("FCB_SRC", "/repo/src"), "freecad": ".".join(FreeCAD.Version()[:3]), "objects": len(doc.Objects),
       "links": links, "digest": digest, "digest_stable": same, "cold": cold, "cached": summary(cached), "fresh": summary(fresh)}
json.dump(out, open(os.environ["FCB_TIMING_OUT"], "w"), indent=2)
print(json.dumps({k: v for k, v in out.items() if k not in ("cached", "fresh")}), summary(cached)["median"], summary(fresh)["median"])
os._exit(0)
