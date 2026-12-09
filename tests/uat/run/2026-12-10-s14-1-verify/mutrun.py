"""Run the 14.1 infc tests against one mutant tree: MUT_ROOT=<tree> freecadcmd mutrun.py"""
import os, sys, unittest
root = os.environ["MUT_ROOT"]
sys.path.insert(0, root + "/src"); sys.path.insert(0, root + "/tests")
import freecad_buddy
print("SRC", freecad_buddy.__file__, file=sys.stderr)
names = ["infc.test_mutation_protocol", "infc.test_preview"]
suite = unittest.TestLoader().loadTestsFromNames(names)
r = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(suite)
for test, _ in r.failures + r.errors:
    print("DEAD", test.id(), file=sys.stderr)
print("MUT", os.path.basename(root), "ran", r.testsRun, "failures", len(r.failures) + len(r.errors), file=sys.stderr)
