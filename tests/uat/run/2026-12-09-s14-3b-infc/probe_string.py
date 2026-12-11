import os, sys, tempfile, shutil
sys.path.insert(0, "/repo/src")
import FreeCAD as App
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from freecad_buddy.usecases import features
    d = App.newDocument("s"); v = d.addObject("App::VarSet", "P")
    v.addProperty("App::PropertyString", "s", "x")
    tmp = tempfile.mkdtemp(); counter = [0]
    def roundtrip(text):
        v.s = text
        counter[0] += 1
        path = f"{tmp}/r{counter[0]}.FCStd"
        d.saveCopy(path)
        r = App.openDocument(path)
        got = r.getObject("P").s
        App.closeDocument(r.Name)
        return got
    accepted = [c for c in range(1, 0x110000) if not features._unstorable(chr(c))]
    def ok(codes):
        t = "".join(chr(c) for c in codes); return roundtrip(t) == t
    results = []
    for prefix in range(0, 6):
        t = "a" * prefix + "㳘" * 40000
        r = roundtrip(t)
        bad = [i for i in range(min(len(t), len(r))) if t[i] != r[i]][:3]
        results.append((prefix, r == t, len(r) - len(t), bad, [len(("a" * prefix + "㳘" * i).encode()) for i in bad]))
    say("3-byte straddle", results)
    results = []
    for prefix in range(0, 4):
        t = "a" * prefix + "é" * 60000
        r = roundtrip(t)
        bad = [i for i in range(min(len(t), len(r))) if t[i] != r[i]][:3]
        results.append((prefix, r == t, len(r) - len(t), bad))
    say("2-byte straddle", results)
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
