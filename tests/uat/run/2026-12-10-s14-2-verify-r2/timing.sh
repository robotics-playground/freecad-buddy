#!/bin/sh
# One container session, GUI FreeCAD stopped. Alternates base/head: sketch_create n=5 x2 each,
# fingerprint cold/cached/fresh n=5 each, link hit rate at head. Copy is git-ignored, never saved.
R=/repo/tests/uat/run/2026-12-10-s14-2-verify-r2
COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd
T=/tmp/fcb-verify-142b
run() { # <script> <out> [env...]
  script=$1; out=$2; shift 2
  d=$T/bench
  docker exec -u cua -e FCB_DRAWER_COPY=$COPY -e FCB_TIMING_OUT=$R/$out "$@" fcb-desktop sh -c \
    "rm -rf $d && mkdir -p $d && cd $d && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg $script" \
    > /dev/null 2>&1
  echo "$out exit $?"
}
SK="-e FCB_TIMING_PHASES=sketch_create -e FCB_TIMING_N=5"
run $T/3e2142b0/scripts/automation/time_snapshot_phase.py sk-base1.json $SK -e FCB_COMMIT=3e2142b0
run $T/head/scripts/automation/time_snapshot_phase.py sk-head1.json $SK -e FCB_COMMIT=a62105e6
run $T/3e2142b0/scripts/automation/time_snapshot_phase.py sk-base2.json $SK -e FCB_COMMIT=3e2142b0
run $T/head/scripts/automation/time_snapshot_phase.py sk-head2.json $SK -e FCB_COMMIT=a62105e6
run $R/fp_bench.py fp-base.json -e FCB_SRC=$T/3e2142b0/src -e FCB_TIMING_N=5
run $R/fp_bench.py fp-head.json -e FCB_SRC=$T/head/src -e FCB_TIMING_N=5
run $R/hit_rate.py hit-head.json -e FCB_SRC=$T/head/src
