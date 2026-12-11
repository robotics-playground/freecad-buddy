"""Run chosen infc modules/tests under freecadcmd: ``freecadcmd run_infc.py -- <dotted names>``."""

import sys
import unittest
from pathlib import Path

import os

REPO = Path(os.environ.get("FCB_ROOT", "/repo"))
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests"))
names = [a for a in sys.argv if a.startswith("infc.")]
suite = unittest.TestLoader().loadTestsFromNames(names)
result = unittest.TextTestRunner(verbosity=2, stream=sys.stderr).run(suite)
sys.exit(0 if result.wasSuccessful() else 1)
