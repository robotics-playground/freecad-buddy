#!/bin/sh
# RT-2 re-score: runs the export and shape fault scorers as __main__ with the container's FreeCAD
# Python on a private copy of the working tree (rescore-tree.tar, packed on the host), then saves
# the merged validators.yaml beside this script. usage (host):
#   docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10-gates/rescore.sh
G=/repo/tests/uat/run/2026-12-11-s14-10-gates
W=/tmp/fcb-1410-rescore
rm -rf $W && mkdir -p $W/home && cd $W && tar -xf $G/rescore-tree.tar
export HOME=$W/home FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir
for s in benchmarks/g0/export-fault-injection/score_export_verify.py \
         benchmarks/g0/fault-injection/score_verify_shape.py; do
  timeout 1500 fcb-py -u $W/$s > $W/out.log 2>&1; rc=$?
  echo "=== rc=$rc $s"
  grep -E "NameError|sensitivity=|wrote|BARS" $W/out.log
done
cp $W/benchmarks/_registry/validators.yaml $G/validators.rt2.yaml
rm -rf $W
