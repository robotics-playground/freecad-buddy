"""Run chosen infc modules (argv after the script name) inside freecadcmd. Tooling only."""
import faulthandler, os, sys, unittest
faulthandler.enable(all_threads=True)
sys.path.insert(0, "/repo/src")
sys.path.insert(0, "/repo/tests")
names = [a for a in sys.argv[1:] if a.startswith("infc.")]
suite = unittest.TestLoader().loadTestsFromNames(names)
result = unittest.TextTestRunner(verbosity=2, stream=sys.stderr).run(suite)
sys.stderr.flush()
os._exit(0 if result.wasSuccessful() else 1)
