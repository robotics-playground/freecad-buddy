import sys, unittest
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests"); sys.path.insert(0, "/repo")
names = [a for a in sys.argv if a.startswith("tests.infc.")]
suite = unittest.TestLoader().loadTestsFromNames(names)
r = unittest.TextTestRunner(verbosity=2, stream=sys.stderr).run(suite)
sys.exit(0 if r.wasSuccessful() else 1)
