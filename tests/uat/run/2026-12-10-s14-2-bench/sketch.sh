#!/bin/sh
# usage: sketch.sh <tool path in container> <out.json> <commit>   (sketch_create phase only, n=5)
tool=$1; out=$2; commit=$3
d=/tmp/fcb-bench-14-2-sketch
docker exec -u cua -e FCB_TIMING_PHASES=sketch_create -e FCB_TIMING_N=5 -e FCB_COMMIT=$commit -e FCB_DRAWER_COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd -e FCB_TIMING_OUT=$out fcb-desktop sh -c "rm -rf $d && mkdir -p $d && cd $d && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg $tool"
