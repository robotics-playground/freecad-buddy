#!/bin/sh
# usage: infc.sh <root> <log> <timeout_s> <dotted names...>
ROOT=$1; LOG=$2; TO=$3; shift 3
W=/tmp/fcb-verify-148c/run-$(basename $ROOT)
mkdir -p $W && cd $W && rm -rf home workdir
PYTHONPATH=/opt/fcb-site FCB_ROOT=$ROOT FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir \
  timeout $TO /opt/freecad/AppRun freecadcmd -u $W/user.cfg -s $W/system.cfg /repo/tests/uat/run/2026-12-11-s14-8-verify-r3/run_infc.py -- "$@" > $LOG 2>&1
echo rc=$? >> $LOG
