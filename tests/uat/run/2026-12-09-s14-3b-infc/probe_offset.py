import os, sys
sys.path.insert(0, "/repo/src"); sys.path.insert(0, "/repo/tests")
out = open("/tmp/pt/result.txt", "w")
def say(*x): out.write(" ".join(str(i) for i in x) + "\n"); out.flush()
try:
    from infc import test_feature_parameters as t
    class Spy(t.MultiByteOffsetRollbackTest):
        def assertTrue(self, expr, msg=None):
            say("assertTrue", expr, msg)
    c = Spy("test_Should_never_report_a_changed_string_as_restored_When_the_snapshot_reopens_it_changed"); c.setUp()
    import freecad_buddy.usecases.features as f
    orig = c.assertTrue
    c.test_Should_never_report_a_changed_string_as_restored_When_the_snapshot_reopens_it_changed()
except BaseException:
    import traceback; say(traceback.format_exc())
out.close(); os._exit(0)
