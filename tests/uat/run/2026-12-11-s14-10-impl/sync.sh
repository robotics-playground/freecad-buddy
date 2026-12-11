#!/bin/sh
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10-impl/sync.sh <label>
# Extracts tree.tgz (the working tree, packed on the host) into /tmp/fcb-1410/<label>.
W=/tmp/fcb-1410/$1
rm -rf $W && mkdir -p $W/home && cd $W && tar -xzf /repo/tests/uat/run/2026-12-11-s14-10-impl/tree.tgz 2>/dev/null
echo "synced $W"
