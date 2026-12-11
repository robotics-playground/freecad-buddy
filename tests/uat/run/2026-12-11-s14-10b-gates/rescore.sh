#!/bin/sh
# Re-scores the shape and G2 suites as __main__ with the container's FreeCAD Python on a private
# copy of HEAD (rescore-tree.tar, git archive on the host); saves the merged validators.yaml.
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10b-gates/rescore.sh
G=/repo/tests/uat/run/2026-12-11-s14-10b-gates
W=/tmp/fcb-1410b-rescore
rm -rf $W && mkdir -p $W/home && cd $W && tar -xf $G/rescore-tree.tar
export HOME=$W/home FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir
: > $G/rescore.log
for s in benchmarks/g0/fault-injection/score_verify_shape.py \
         benchmarks/g2/fault-injection/score_g2_infc.py; do
  echo "=== $s" >> $G/rescore.log
  timeout 2400 fcb-py -u $W/$s >> $G/rescore.log 2>&1
  echo "=== rc=$? $s" >> $G/rescore.log
done
cp $W/benchmarks/_registry/validators.yaml $G/validators.rescored.yaml
rm -rf $W
