#!/bin/sh
# usage: timing.sh <tree in container> <out name> <commit>; one session, alternate runs, n=5
tree=$1; out=$2; commit=$3
d=/tmp/fcb-verify-142/bench
docker exec -u cua -e FCB_TIMING_PHASES=sketch_create -e FCB_TIMING_N=5 -e FCB_COMMIT=$commit -e FCB_DRAWER_COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd -e FCB_TIMING_OUT=/repo/tests/uat/run/2026-12-10-s14-2-verify/$out fcb-desktop sh -c "rm -rf $d && mkdir -p $d && cd $d && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg $tree/scripts/automation/time_snapshot_phase.py"
