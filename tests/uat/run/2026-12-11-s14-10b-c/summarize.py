"""Phase table from an instrument.py timeline: summarize.py <timeline.jsonl> [...]."""

import json
import sys


def phases(path):
    rows = [json.loads(line) for line in open(path)]
    marks = {}
    proof_fps = []
    for row in rows:
        key = (row["event"], row.get("fn"))
        if key == ("start", "fingerprint") and marks.get("prove_start") is not None:
            proof_fps.append({"start": row["t"]})
        if key == ("end", "fingerprint") and proof_fps and "end" not in proof_fps[-1]:
            proof_fps[-1].update(end=row["t"], changed=row.get("massprops_changed_vs_first"))
        name = {
            ("start", "phase:gate_fingerprint"): "gate_start",
            ("end", "phase:gate_fingerprint"): "gate_end",
            ("end", "phase:snapshot"): "snapshot_end",
            ("start", "phase:recompute"): "recompute_start",
            ("end", "phase:recompute"): "recompute_end",
            ("end", "recompute_and_verify"): "verify_end",
            ("start", "close_pending_transaction"): "abort_end",
            ("start", "_prove_rollback"): "prove_start",
            ("start", "_restore_from_snapshot"): "restore_start",
            ("end", "_restore_from_snapshot"): "restore_end",
            ("end", "_prove_rollback"): "prove_end",
            ("end", "_audit_after"): "done",
        }.get(key)
        if name and name not in marks:
            marks[name] = row["t"]
        elif name in ("abort_end",) and "verify_end" in marks:
            marks[name] = row["t"]
    m = marks
    table = {
        "gate fingerprint": m["gate_end"] - m["gate_start"],
        "snapshot": m["snapshot_end"] - m["gate_end"],
        "op recompute": m["recompute_end"] - m["recompute_start"],
        "post-verify": m["verify_end"] - m["recompute_end"],
        "abortTransaction": m["abort_end"] - m["verify_end"],
        "recompute after abort": m["prove_start"] - m["abort_end"],
    }
    for index, fp in enumerate(proof_fps, 1):
        table[f"proof fingerprint {index}"] = fp["end"] - fp["start"]
    if "restore_start" in m:
        table["restore (close + open)"] = m["restore_end"] - m["restore_start"]
        table["recompute after restore"] = proof_fps[-1]["start"] - m["restore_end"]
    table["total (gate start to audit)"] = m["done"] - m["gate_start"]
    return table, [fp.get("changed") for fp in proof_fps]


paths = sys.argv[1:]
results = [phases(path) for path in paths]
names = list(dict.fromkeys(name for table, _ in results for name in table))
print("| Phase | " + " | ".join(p.split("/")[-1] for p in paths) + " |")
print("| --- |" + " --- |" * len(paths))
for name in names:
    cells = [f"{table[name]:.2f}" if name in table else "-" for table, _ in results]
    print(f"| {name} | " + " | ".join(cells) + " |")
for path, (_, changed) in zip(paths, results):
    print(path.split("/")[-1], "proof fingerprint changed vs gate:", changed)
