"""Build mutants of an export of a62105e6. Usage: make_mutants.py <clean export> <out dir>."""

import pathlib
import shutil
import sys

base = pathlib.Path(sys.argv[1])
out = pathlib.Path(sys.argv[2])
FP = "src/freecad_buddy/usecases/fingerprint.py"
DOC = "src/freecad_buddy/usecases/documents.py"
TX = "src/freecad_buddy/usecases/transaction.py"

LINK_TYPES = '_LINK_TYPES = ("App::Link", "App::LinkElement")'
ARRAY_TYPES = (
    '_LINK_TYPES = ("App::Link", "App::LinkElement", "Part::LinkArray", "Part::LinkArrayLinear",'
    ' "Part::LinkArrayPolar", "Part::LinkArrayCircular", "Part::LinkArrayPath",'
    ' "Part::LinkArrayPoint")'
)
SKIP = "                if name in _KEY_EXCLUDED_PROPERTIES:\n"
SKIP_OUTPUT = (
    '                if name in _KEY_EXCLUDED_PROPERTIES or "Output" in member.getPropertyStatus(name):\n'
)

M = {
    "f1-linkarray-is-link": [(FP, LINK_TYPES, ARRAY_TYPES, 1)],
    "f2-output-filter": [(FP, SKIP, SKIP_OUTPUT, 1)],
    "f12-linkarray-and-output": [(FP, LINK_TYPES, ARRAY_TYPES, 1), (FP, SKIP, SKIP_OUTPUT, 1)],
    "f3-no-target": [
        (FP, 'digest.update(usable[target.Name]["brep_sha256"].encode("ascii"))', "pass", 1)
    ],
    "f4-no-linktransform": [
        (FP, SKIP, '                if name in _KEY_EXCLUDED_PROPERTIES or name == "LinkTransform":\n', 1)
    ],
    "f5-no-subobject-guard": [(FP, "                or _names_sub_object(member)\n", "", 1)],
    "f6-undo-uses-link-cache": [
        (DOC, "fingerprint(document, link_cache=False)", "fingerprint(document)", 2)
    ],
    "f6b-undo-before-only": [
        (DOC, "before = fingerprint(document, link_cache=False)", "before = fingerprint(document)", 1)
    ],
    "f6c-undo-after-only": [
        (DOC, "after = fingerprint(document, link_cache=False)", "after = fingerprint(document)", 1)
    ],
    "f7-proof-reads-cache": [
        (TX, "fingerprint(document, fresh=True)", "fingerprint(document)", 1),
        (TX, "fingerprint(restored, fresh=True)", "fingerprint(restored)", 1),
    ],
    "f7b-proof-first-only": [(TX, "fingerprint(document, fresh=True)", "fingerprint(document)", 1)],
    "f8-no-elements": [
        (FP, 'return [obj, *(getattr(obj, "ElementList", None) or [])]', "return [obj]", 1)
    ],
}
for name, edits in M.items():
    target = out / name
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(base / "src", target / "src")
    shutil.copytree(base / "tests", target / "tests")
    for rel, old, new, count in edits:
        path = target / rel
        text = path.read_text()
        assert text.count(old) == count, (name, rel, text.count(old))
        path.write_text(text.replace(old, new))
    print(name, "ok")
