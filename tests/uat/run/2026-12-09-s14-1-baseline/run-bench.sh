#!/bin/sh
# usage: run-bench.sh <out.json>
mkdir -p /tmp/fcb-bench && cd /tmp/fcb-bench
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-bench/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-bench/workdir \
FCB_DRAWER_COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd FCB_TIMING_OUT="$1" \
exec /opt/freecad/AppRun freecadcmd -u /tmp/fcb-bench/user.cfg -s /tmp/fcb-bench/system.cfg /repo/scripts/automation/time_snapshot_phase.py
