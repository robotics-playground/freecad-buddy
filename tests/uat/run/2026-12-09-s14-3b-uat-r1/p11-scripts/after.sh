#!/bin/bash
cd /Users/tannt/Work/GIT/Personal/Sources/freecad-buddy/tests/uat/run/2026-12-09-s14-3b-uat-r1/p11-scripts
./fp.sh proxy.py "view_fit_viewport={\"doc\":\"$2\"}" 2>&1 | tail -1 | cut -c1-200
sleep 2; python3 gui.py cap $1-after.png
