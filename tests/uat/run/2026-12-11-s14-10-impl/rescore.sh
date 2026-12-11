#!/bin/sh
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10-impl/rescore.sh
# Re-scores the export, render and G2 suites in a private copy of the working tree (tree.tgz),
# each started as __main__ with the FreeCAD Python, and copies the merged validators.yaml out.
OUT=/repo/tests/uat/run/2026-12-11-s14-10-impl
W=/tmp/fcb-1410/score
rm -rf $W && mkdir -p $W/home && cd $W && tar -xzf $OUT/tree.tgz
export HOME=$W/home FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir
: > $OUT/rescore.log
for s in benchmarks/g0/export-fault-injection/score_export_verify.py \
         benchmarks/g0/render-fault-injection/score_render_tone.py \
         benchmarks/g2/fault-injection/score_g2_infc.py \
         benchmarks/g0/fault-injection/score_verify_shape.py \
         benchmarks/g0/collect_evidence_infc.py; do
  args=""
  case $s in *collect_evidence*) args="--run rescore-probe";; esac
  echo "=== $s" >> $OUT/rescore.log
  timeout 2400 fcb-py -u $W/$s $args >> $OUT/rescore.log 2>&1
  echo "=== rc=$? $s" >> $OUT/rescore.log
done
cp $W/benchmarks/_registry/validators.yaml $OUT/validators.rescored.yaml
ls $W/benchmarks/gate-artifacts/g0/rescore-probe/evidence >> $OUT/rescore.log 2>&1
echo done >> $OUT/rescore.log
