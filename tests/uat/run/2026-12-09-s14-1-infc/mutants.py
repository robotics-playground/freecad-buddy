import sys, unittest, contextlib, os
sys.path.insert(0,"/repo/src"); sys.path.insert(0,"/repo/tests")
import FreeCAD as App
from freecad_buddy.usecases import shim
real=shim.snapshot_save_settings
def no_restore(parameters=None):
    @contextlib.contextmanager
    def cm():
        g=App.ParamGet("User parameter:BaseApp/Preferences/Document")
        g.SetBool("SaveBinaryBrep",True); g.SetInt("CompressionLevel",shim.SNAPSHOT_COMPRESSION_LEVEL)
        yield
    return cm()
mut=os.environ["MUT"]
if mut=="noop": shim.snapshot_save_settings=lambda parameters=None: contextlib.nullcontext()
elif mut=="norestore": shim.snapshot_save_settings=no_restore
suite=unittest.TestLoader().loadTestsFromName("infc.test_mutation_protocol.SnapshotSaveSettingsTest")
r=unittest.TextTestRunner(stream=sys.stderr,verbosity=0).run(suite)
print("MUT",mut,"failures",len(r.failures)+len(r.errors),file=sys.stderr)
