"""Median four-phase sum (gate fingerprint + snapshot + fingerprint after + post-verify) per run."""
import json, statistics, sys
from pathlib import Path
here = Path(__file__).parent
for run in sorted(p for p in here.iterdir() if p.is_dir()):
    samples = json.loads((run / "samples.json").read_text())["samples"]
    four = [s["gate_fingerprint"] + s["snapshot"] + s["fingerprint_after"] + s["post_verify"] for s in samples]
    phases = {k: round(statistics.median(s[k] for s in samples), 2) for k in samples[0]}
    print(f"{run.name}: n={len(samples)} median four-phase {statistics.median(four):.2f} ms {phases}")
