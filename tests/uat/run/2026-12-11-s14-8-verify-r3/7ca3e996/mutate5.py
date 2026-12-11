"""S1 mutant of the 7ca3e996 export: properties_snapshot reads _ElementMapVersion again."""
import pathlib
import shutil
import sys

export = pathlib.Path(sys.argv[1])
d = pathlib.Path(sys.argv[2]) / "S1_no_element_map_skip"
if d.exists():
    shutil.rmtree(d)
shutil.copytree(export / "src", d / "src")
shutil.copytree(export / "tests", d / "tests")
p = d / "src/freecad_buddy/usecases/shim.py"
t = p.read_text()
old = "            if name == _UNSTABLE_PROPERTY:\n                continue\n"
assert t.count(old) == 1
p.write_text(t.replace(old, ""))
print("made", d.name)
