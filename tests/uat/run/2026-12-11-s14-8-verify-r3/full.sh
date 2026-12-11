#!/bin/sh
# usage: full.sh <root> <log>   (full infc of the tree at <root>, private work dir)
ROOT=$1; LOG=$2
W=/tmp/fcb-verify-148c/full-$(basename $ROOT)
mkdir -p $W && cd $W && rm -rf home workdir
PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir \
  timeout 3000 /opt/freecad/AppRun freecadcmd -u $W/user.cfg -s $W/system.cfg $ROOT/tests/run_tests.py > $LOG 2>&1
echo rc=$? >> $LOG
