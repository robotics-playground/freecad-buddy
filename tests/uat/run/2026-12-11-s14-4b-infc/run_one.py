import faulthandler
import sys

faulthandler.dump_traceback_later(14, exit=False, file=sys.stdout)

sys.path[:0] = ["/repo/src", "/repo/tests"]
import FreeCAD  # noqa: F401,E402

# Importing FreeCAD puts the installed addon first on sys.path; test the repo source instead.
for _name in [n for n in sys.modules if n == "freecad_buddy" or n.startswith("freecad_buddy.")]:
    del sys.modules[_name]
sys.path[:0] = ["/repo/src", "/repo/tests"]

import os as _os  # noqa: E402
import unittest as _unittest  # noqa: E402

_suite = _unittest.defaultTestLoader.loadTestsFromName(sys.argv[1])
_result = _unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(_suite)
sys.stdout.flush()
_os._exit(0 if _result.wasSuccessful() else 1)
