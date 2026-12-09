#!/bin/sh
# usage: infc_b3.sh <logname> module...   (private path, one run at a time; no rm)
log=$1; shift
d=/tmp/fcb-infc-b3/$log
docker exec -u cua fcb-desktop sh -c "mkdir -p $d && cd $d && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg /repo/tests/uat/run/2026-12-09-s14-3b-infc/run_modules.py $*" > "/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-infc/$log.log" 2>&1; echo "exit=$?" >> "/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-infc/$log.log"
