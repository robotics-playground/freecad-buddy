#!/bin/sh
# usage: infc.sh <logname> [module ...]; no module = whole suite
log=$1; shift
if [ $# -eq 0 ]; then script=/repo/tests/run_tests.py; else script=/repo/tests/uat/run/2026-12-09-s14-3b-infc/run_modules.py; fi
docker exec -u cua fcb-desktop sh -c "rm -rf /tmp/fcb-infc && mkdir -p /tmp/fcb-infc && cd /tmp/fcb-infc && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-infc/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-infc/workdir /opt/freecad/AppRun freecadcmd -u /tmp/fcb-infc/user.cfg -s /tmp/fcb-infc/system.cfg $script $*" > "/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-infc/$log.log" 2>&1; echo "exit=$?" >> "/Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-infc/$log.log"
