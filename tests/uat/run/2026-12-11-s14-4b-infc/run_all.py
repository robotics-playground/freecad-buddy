import sys

sys.path[:0] = ["/repo/src", "/repo/tests"]
import FreeCAD  # noqa: F401,E402

import os as _os  # noqa: E402
import unittest as _unittest  # noqa: E402

for _name in [n for n in sys.modules if n == "freecad_buddy" or n.startswith("freecad_buddy.")]:
    del sys.modules[_name]
sys.path[:0] = ["/repo/src", "/repo/tests"]
_suite = _unittest.defaultTestLoader.discover("/repo/tests/infc", top_level_dir="/repo/tests")
_result = _unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(_suite)
sys.stdout.flush()
_os._exit(0 if _result.wasSuccessful() else 1)
