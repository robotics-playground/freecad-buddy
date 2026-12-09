#!/bin/bash
# fcb-py with the installed addon package on PYTHONPATH. usage: fp.sh [-e NAME=val]... script args
EV=()
while [ "$1" = "-e" ]; do EV+=(-e "$2"); shift 2; done
A=$(printf '%q ' "$@")
docker exec -u cua "${EV[@]}" fcb-desktop sh -c "cd /repo/tests/uat/run/2026-12-09-s14-3b-uat-r1/p11-scripts && PYTHONPATH=/home/cua/.local/share/FreeCAD/v26-3/Mod/FreeCADBuddy:\$PYTHONPATH fcb-py $A"
