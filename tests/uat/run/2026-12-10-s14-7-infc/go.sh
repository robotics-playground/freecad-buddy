#!/bin/sh
docker exec -u cua fcb-desktop sh -c "mkdir -p /tmp/fcb-infc && cd /tmp/fcb-infc && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-infc/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-infc/workdir /opt/freecad/AppRun freecadcmd -u /tmp/fcb-infc/user.cfg -s /tmp/fcb-infc/system.cfg /repo/tests/uat/run/2026-12-10-s14-7-infc/run_one.py $* 2>&1"
