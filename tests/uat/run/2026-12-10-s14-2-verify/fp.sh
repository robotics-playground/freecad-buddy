#!/bin/sh
# usage: fp.sh <src dir in container> <out name>; fingerprint cold, cached n=5, fresh n=5
src=$1; out=$2
d=/tmp/fcb-verify-142/bench
docker exec -u cua -e FCB_SRC=$src -e FCB_TIMING_N=5 -e FCB_DRAWER_COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd -e FCB_TIMING_OUT=/repo/tests/uat/run/2026-12-10-s14-2-verify/$out fcb-desktop sh -c "rm -rf $d && mkdir -p $d && cd $d && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg /repo/tests/uat/run/2026-12-10-s14-2-verify/fp_bench.py"
