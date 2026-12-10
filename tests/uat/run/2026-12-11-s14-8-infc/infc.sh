#!/bin/sh
# usage: infc.sh infc.test_module [...]
mkdir -p /tmp/fcb-infc8 && cd /tmp/fcb-infc8 && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=/tmp/fcb-infc8/home FREECAD_BUDDY_WORKDIR=/tmp/fcb-infc8/workdir /opt/freecad/AppRun freecadcmd -u /tmp/fcb-infc8/user.cfg -s /tmp/fcb-infc8/system.cfg /repo/tests/uat/run/2026-12-11-s14-8-infc/run_one.py "$@" 2>&1
