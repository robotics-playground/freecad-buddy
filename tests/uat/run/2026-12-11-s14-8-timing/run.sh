#!/bin/sh
mkdir -p /tmp/fcb-bench8 && cd /tmp/fcb-bench8
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-bench8/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-bench8/workdir \
FCB_DRAWER_COPY=/repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd FCB_TIMING_OUT="$1" FCB_TIMING_RUNS="${2:-3}" \
exec /opt/freecad/AppRun freecadcmd -u /tmp/fcb-bench8/user.cfg -s /tmp/fcb-bench8/system.cfg /repo/scripts/automation/time_batch.py
