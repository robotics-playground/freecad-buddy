import sys, unittest
sys.path.insert(0,"/repo/src"); sys.path.insert(0,"/repo/tests")
class R(unittest.TextTestResult):
    def startTest(self,t):
        sys.stderr.write("\n#### "+t.id()+"\n"); sys.stderr.flush(); super().startTest(t)
import contextlib
from freecad_buddy.usecases import shim
shim.snapshot_save_settings=lambda parameters=None: contextlib.nullcontext()
suite=unittest.TestLoader().loadTestsFromName("infc.test_mutation_protocol")
unittest.TextTestRunner(stream=sys.stderr,verbosity=0,resultclass=R).run(suite)
