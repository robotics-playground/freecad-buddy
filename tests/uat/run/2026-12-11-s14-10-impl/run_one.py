import os
import sys
import unittest

sys.path.insert(0, "/repo/src")
sys.path.insert(0, "/repo/tests")
names = [a for a in sys.argv if a.startswith("infc.")]
suite = unittest.defaultTestLoader.loadTestsFromNames(names)
res = unittest.TextTestRunner(verbosity=2, stream=sys.stderr).run(suite)
sys.stderr.write(
    "RESULT ok=%s run=%d fail=%d err=%d\n"
    % (res.wasSuccessful(), res.testsRun, len(res.failures), len(res.errors))
)
sys.stderr.flush()
os._exit(0 if res.wasSuccessful() else 1)
