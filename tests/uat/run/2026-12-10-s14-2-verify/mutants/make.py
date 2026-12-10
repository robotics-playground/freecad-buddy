import shutil, sys, pathlib
base = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2])
FP = "src/freecad_buddy/usecases/fingerprint.py"
DOC = "src/freecad_buddy/usecases/documents.py"
TX = "src/freecad_buddy/usecases/transaction.py"
M = {
 "m1-no-target": [(FP, 'digest.update(usable[target.Name]["brep_sha256"].encode("ascii"))', 'pass', 1)],
 "m2-no-linktransform": [(FP, '                if "Output" in member.getPropertyStatus(name):', '                if name == "LinkTransform" or "Output" in member.getPropertyStatus(name):', 1)],
 "m3-no-subobject-guard": [(FP, '                or _names_sub_object(member)\n', '', 1)],
 "m4-undo-uses-link-cache": [(DOC, 'fingerprint(document, link_cache=False)', 'fingerprint(document)', 2)],
 "m4b-undo-before-only": [(DOC, 'before = fingerprint(document, link_cache=False)', 'before = fingerprint(document)', 1)],
 "m5-proof-reads-cache": [(TX, 'fingerprint(document, fresh=True)', 'fingerprint(document)', 1), (TX, 'fingerprint(restored, fresh=True)', 'fingerprint(restored)', 1)],
 "m5b-proof-link-cache-only": [(TX, 'fingerprint(document, fresh=True)', 'fingerprint(document, fresh=False)', 1)],
}
for name, edits in M.items():
    d = out / name
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(base, d)
    for rel, old, new, count in edits:
        p = d / rel; t = p.read_text()
        assert t.count(old) == count, (name, rel, t.count(old))
        p.write_text(t.replace(old, new))
    print(name, "ok")
