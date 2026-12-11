#!/bin/sh
# usage: infc.sh <logname> <script> [module ...]; private /tmp path per log, never the addon install
log=$1; script=$2; shift; shift
d=/tmp/fcb-infc-14-2/$log
docker exec -u cua fcb-desktop sh -c "rm -rf $d && mkdir -p $d && cd $d && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg $script $*" > "/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-10-s14-2-infc/$log.log" 2>&1; echo "exit=$?" >> "/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-10-s14-2-infc/$log.log"
