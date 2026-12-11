#!/bin/sh
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10-impl/infc.sh infc.test_module [...]
W=/tmp/fcb-1410/infc
mkdir -p $W && cd $W && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir \
  timeout 1800 /opt/freecad/AppRun freecadcmd -u $W/user.cfg -s $W/system.cfg /repo/tests/uat/run/2026-12-11-s14-10-impl/run_one.py "$@" 2>&1
