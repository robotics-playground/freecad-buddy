#!/bin/sh
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-9-verify/full.sh <src-root> <log>
# <src-root> holds src/ and tests/ (/repo for the real run, /tmp/fcb-verify-149/<m> for a mutant)
W=/tmp/fcb-verify-149/run-$(basename $2 .log)
mkdir -p $W && cd $W && rm -rf home workdir
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir \
  timeout 3000 /opt/freecad/AppRun freecadcmd -u $W/user.cfg -s $W/system.cfg $1/tests/run_tests.py > $2 2>&1
echo rc=$? >> $2
