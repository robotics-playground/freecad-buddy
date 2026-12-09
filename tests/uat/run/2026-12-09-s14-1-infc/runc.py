import sys, unittest
sys.path.insert(0,"/repo/src"); sys.path.insert(0,"/repo/tests")
class R(unittest.TextTestResult):
    def startTest(self,t):
        sys.stderr.write("\n#### "+t.id()+"\n"); sys.stderr.flush(); super().startTest(t)
suite=unittest.TestLoader().loadTestsFromName("infc.test_mutation_protocol.SnapshotSaveSettingsTest")
unittest.TextTestRunner(stream=sys.stderr,verbosity=0,resultclass=R).run(suite)
