"""Run named infc modules against a tree. Args: <tree> infc.<module> ... (under freecadcmd)."""

import faulthandler
import os
import sys
import unittest

faulthandler.enable(all_threads=True)
root = [a for a in sys.argv[1:] if a.startswith("/tmp/fcb-verify-142b/")][-1]
sys.path.insert(0, root + "/src")
sys.path.insert(0, root + "/tests")
names = [a for a in sys.argv[1:] if a.startswith("infc.")]
suite = unittest.TestLoader().loadTestsFromNames(names)
result = unittest.TextTestRunner(verbosity=1, stream=sys.stderr).run(suite)
sys.stderr.flush()
os._exit(0 if result.wasSuccessful() else 1)
