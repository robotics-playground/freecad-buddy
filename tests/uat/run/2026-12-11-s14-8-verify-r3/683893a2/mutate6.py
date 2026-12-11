"""Mutants of the 683893a2 export: exact-string edits in usecases/transaction.py."""
import pathlib
import shutil
import sys

export = pathlib.Path(sys.argv[1])
out = pathlib.Path(sys.argv[2])
X = "src/freecad_buddy/usecases/transaction.py"
M = {
    # W1: every owner taken from the baseline: no written reference is read at all.
    "W1_all_owners_from_baseline": [(X,
        "    return unchanged + tnp_guard.snapshot_references(document, owners)\n",
        "    return list(refs_before)\n")],
    # W2: the touched set is dropped: the read uses no owner.
    "W2_no_touched_owners": [(X, "    owners = set(touched)\n", "    owners = set()\n")],
    # W3: the old whole-document read: a write to an unreported object counts as written.
    "W3_whole_document_read": [(X,
        "    refs_written = _written_references(document, touched, refs_before)\n",
        "    refs_written = tnp_guard.snapshot_references(document)\n")],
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
