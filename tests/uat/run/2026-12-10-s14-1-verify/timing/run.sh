#!/bin/sh
# usage: run.sh <tree under the verify folder> <commit> <out.json>
V=/repo/tests/uat/run/2026-12-10-s14-1-verify
rm -rf /tmp/fcbv-bench && mkdir -p /tmp/fcbv-bench && cd /tmp/fcbv-bench
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcbv-bench/home FREECAD_BUDDY_WORKDIR=/tmp/fcbv-bench/workdir \
FCB_DRAWER_COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd FCB_TIMING_OUT="$3" FCB_TIMING_N=5 \
FCB_TIMING_PHASES=sketch_create FCB_COMMIT="$2" FCB_IMAGE_ID=sha256:a27ce22014badb02a12026c36f52adc6c162bccafd50dfd1c027494eafdcb5c8 \
exec /opt/freecad/AppRun freecadcmd -u /tmp/fcbv-bench/user.cfg -s /tmp/fcbv-bench/system.cfg $V/$1/scripts/automation/time_snapshot_phase.py
