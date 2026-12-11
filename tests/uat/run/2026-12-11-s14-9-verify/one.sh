#!/bin/sh
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-9-verify/one.sh <src-root> <log> infc.test_x[.Class.test] ...
R=$1; L=$2; shift 2
W=/tmp/fcb-verify-149/one-$(basename $L .log)
mkdir -p $W && cd $W && rm -rf home workdir
cat > $W/run_one.py <<PY
import os, sys, unittest
sys.path.insert(0, "$R/src")
sys.path.insert(0, "$R/tests")
names = [a for a in sys.argv if a.startswith("infc.")]
suite = unittest.defaultTestLoader.loadTestsFromNames(names)
res = unittest.TextTestRunner(verbosity=2, stream=sys.stderr).run(suite)
sys.stderr.write("RESULT ok=%s run=%d fail=%d err=%d\n" % (res.wasSuccessful(), res.testsRun, len(res.failures), len(res.errors)))
sys.stderr.flush()
os._exit(0 if res.wasSuccessful() else 1)
PY
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir \
  timeout 1200 /opt/freecad/AppRun freecadcmd -u $W/user.cfg -s $W/system.cfg $W/run_one.py "$@" > $L 2>&1
echo rc=$? >> $L
