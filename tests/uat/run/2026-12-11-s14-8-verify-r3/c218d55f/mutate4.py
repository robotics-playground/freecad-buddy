"""S1 mutant of the c218d55f export: properties_snapshot reads _ElementMapVersion again."""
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

# S2: over-broad skip: properties_snapshot skips every property, so a real difference is not seen.
d2 = pathlib.Path(sys.argv[2]) / "S2_skip_every_property"
if d2.exists():
    shutil.rmtree(d2)
shutil.copytree(export / "src", d2 / "src")
shutil.copytree(export / "tests", d2 / "tests")
p2 = d2 / "src/freecad_buddy/usecases/shim.py"
t2 = p2.read_text()
old2 = "            if name == _UNSTABLE_PROPERTY:\n"
assert t2.count(old2) == 1
p2.write_text(t2.replace(old2, "            if True:\n"))
print("made", d2.name)
