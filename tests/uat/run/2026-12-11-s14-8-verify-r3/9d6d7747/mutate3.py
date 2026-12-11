"""Mutants of the 9d6d7747 export: exact-string edits, each must match once."""
import pathlib
import shutil
import sys

export = pathlib.Path(sys.argv[1])
out = pathlib.Path(sys.argv[2])
B = "src/freecad_buddy/usecases/batch.py"
M = {
    # R6: the start-closed names are not seeded into the first close.
    "R6_no_seeding": [(B, "            members: list[str] = list(cleared)\n", "            members: list[str] = []\n")],
    # R7: a delete frees only the listed Names, not the delete plan.
    "R7_no_plan_freeing": [(B, "    return listed + plan\n", "    return listed\n")],
    # F2b: the step's pre-recompute reading becomes the next baseline (stale reading handed on).
    "F2b_stale_baseline_pre_recompute": [
        (B, "                        refs_after: list = []\n",
            "                        refs_after: list = []\n"
            "                        stale_reading = tnp_guard.snapshot_references(batch_document)\n"),
        (B, "                        refs_before = refs_after\n", "                        refs_before = stale_reading\n")],
    # F9: a deferred batch recomputes after every step.
    "F9_deferred_recomputes_per_step": [(B, "                if not recompute and run.last is not None:\n",
        "                if not recompute and run.last is not None:\n                    batch_document.recompute()\n")],
}
for name, edits in M.items():
    d = out / name
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(export / "src", d / "src")
    shutil.copytree(export / "tests", d / "tests")
    shutil.copy(export / "pyproject.toml", d / "pyproject.toml")
    for x in ("benchmarks", "scripts", "skills", "docs"):
        (d / x).symlink_to(export / x)
    for f, old, new in edits:
        p = d / f
        t = p.read_text()
        assert t.count(old) == 1, (name, f, t.count(old))
        p.write_text(t.replace(old, new))
    print("made", name)
