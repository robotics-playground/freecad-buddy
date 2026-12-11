#!/bin/sh
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-9-builder/full.sh /repo/tests/uat/run/2026-12-11-s14-9-builder/infc-full.log
W=/tmp/fcb-149/full
mkdir -p $W && cd $W && rm -rf home workdir
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir \
  timeout 3000 /opt/freecad/AppRun freecadcmd -u $W/user.cfg -s $W/system.cfg /repo/tests/run_tests.py > $1 2>&1
echo rc=$? >> $1
