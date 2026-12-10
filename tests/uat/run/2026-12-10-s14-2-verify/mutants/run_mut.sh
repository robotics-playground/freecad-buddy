#!/bin/sh
# usage: run_mut.sh <mutant> <module>...
m=$1; shift
d=/tmp/fcb-verify-142/runs/$m
docker exec -u cua fcb-desktop sh -c "rm -rf $d && mkdir -p $d && cd $d && cd /tmp/fcb-verify-142/mut/$m/tests && PYTHONPATH=/opt/fcb-site FREECAD_USER_HOME=$d/home FREECAD_BUDDY_WORKDIR=$d/workdir /opt/freecad/AppRun freecadcmd -u $d/user.cfg -s $d/system.cfg /tmp/fcb-verify-142/runmods.py /tmp/fcb-verify-142/mut/$m $*"
