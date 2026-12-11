"""Success-path after-fingerprint when a fin change rebuilds the fuse, for one source tree.

usage: fcb-py -u fp_after_ab.py <tree root> <private copy of the reference copy>
Opens the copy, fills the fingerprint cache, then twice: changes right_fin_round_radius
(+0.2 mm, then back), recomputes, and times fingerprint(doc), which reuses unchanged entries
and computes the rebuilt ones, as fingerprint_after does. The body sits in a function: FreeCAD's
Python drops module globals of a __main__ script (14.10 item a).
"""


def main():
    import os
    import sys
    import time

    args = [a for a in sys.argv[1:] if not a.endswith("fp_after_ab.py")]
    tree, path = args[-2], args[-1]
    sys.path.insert(0, os.path.join(tree, "src"))
    import FreeCAD as App

    from freecad_buddy.usecases.fingerprint import fingerprint

    doc = App.openDocument(path)
    doc.recompute()
    fingerprint(doc)
    varset = doc.getObject("sensor_parameters")
    base = float(varset.right_fin_round_radius)
    for step, value in enumerate((base + 0.2, base), 1):
        varset.right_fin_round_radius = value
        started = time.perf_counter()
        doc.recompute()
        recompute_s = time.perf_counter() - started
        started = time.perf_counter()
        fingerprint(doc)
        spent = time.perf_counter() - started
        print(f"{os.path.basename(tree)} step {step}: recompute {recompute_s:.2f} s, fingerprint {spent:.3f} s")
    sys.stdout.flush()
    os._exit(0)


main()
