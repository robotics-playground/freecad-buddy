#!/bin/sh
# usage: timing_headless.sh <sketches> <runs> <out.json>   (headless, head export, private copy)
W=/tmp/fcb-verify-148c/hl
mkdir -p $W && cd $W && rm -rf home workdir
cp /tmp/fcb-verify-148c/cap6-copy.FCStd $W/copy.FCStd
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir \
FCB_DRAWER_COPY=$W/copy.FCStd FCB_TIMING_OUT=$3 FCB_TIMING_RUNS=$2 FCB_TIMING_SKETCHES=$1 \
  timeout 1500 /opt/freecad/AppRun freecadcmd -u $W/user.cfg -s $W/system.cfg /tmp/fcb-verify-148c/export/scripts/automation/time_batch.py 2>&1 | tail -15
