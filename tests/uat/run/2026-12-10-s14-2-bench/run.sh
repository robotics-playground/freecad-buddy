#!/bin/sh
# usage: run.sh <script> <out.json> [src dir]   (private /tmp path per run; one run at a time)
script=$1; out=$2; src=${3:-/repo/src}
d=/tmp/fcb-bench-14-2
docker exec -u cua -e FCB_SRC=$src -e FCB_DRAWER_COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd -e FCB_TIMING_OUT=$out fcb-desktop sh -c "rm -rf $d && mkdir -p $d && cd $d && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg $script"
