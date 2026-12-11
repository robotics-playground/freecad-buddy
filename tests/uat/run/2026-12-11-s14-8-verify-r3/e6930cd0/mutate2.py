"""Mutants of the e6930cd0 export: exact-string edits, each must match once."""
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
