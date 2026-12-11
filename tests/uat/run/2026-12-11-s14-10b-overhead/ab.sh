#!/bin/sh
# Overhead A/B in one container session: base b7637ab1 vs 14.10b head, alternated, n=20 each run,
# with the container FreeCAD Python. usage (host):
#   docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10b-overhead/ab.sh
O=/repo/tests/uat/run/2026-12-11-s14-10b-overhead
W=/tmp/fcb-1410b-overhead
rm -rf $W && mkdir -p $W/base $W/head $W/home
tar -xf $O/base.tar -C $W/base && tar -xf $O/head.tar -C $W/head
export HOME=$W/home FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir
for round in 1 2; do
  for tree in base head; do
    run=ab-$tree-$round
    timeout 900 fcb-py -u $W/$tree/benchmarks/overhead/measure_overhead.py --run $run --host local/fcb-desktop > $W/$run.log 2>&1
    echo "=== $run rc=$?"
    mkdir -p $O/$run && cp $W/$tree/benchmarks/gate-artifacts/g0/$run/overhead/samples.json $O/$run/
  done
done
# Success-path after-fingerprint on the reference copy, alternated.
cp /repo/tests/uat/run/2026-12-09-s14-1-baseline/copy.FCStd $W/ref.FCStd
for round in 1 2; do
  for tree in base head; do
    cp $W/ref.FCStd $W/ref-$tree-$round.FCStd
    timeout 1200 fcb-py -u $O/fp_after_ab.py $W/$tree $W/ref-$tree-$round.FCStd 2>&1 | grep "step"
  done
done
rm -rf $W
