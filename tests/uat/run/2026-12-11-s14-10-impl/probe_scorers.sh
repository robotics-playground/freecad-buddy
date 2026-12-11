#!/bin/sh
# usage (host): docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10-impl/probe_scorers.sh <label>
# Extracts tree.tgz into a private copy and runs each in-FreeCAD scorer/collector as __main__
# (AppRun python) and as a freecadcmd script, recording the exit code and the last error line.
W=/tmp/fcb-1410/probe-$1
rm -rf $W && mkdir -p $W/home && cd $W && tar -xzf /repo/tests/uat/run/2026-12-11-s14-10-impl/tree.tgz 2>/dev/null
export HOME=$W/home FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir
for s in benchmarks/g0/export-fault-injection/score_export_verify.py \
         benchmarks/g0/fault-injection/score_verify_shape.py \
         benchmarks/g0/render-fault-injection/score_render_tone.py \
         benchmarks/g0/collect_evidence_infc.py \
         benchmarks/g2/fault-injection/score_g2_infc.py; do
  args=""
  case $s in *collect_evidence*) args="--run probe";; esac
  timeout 900 fcb-py -u $W/$s $args > $W/out.log 2>&1; rc=$?
  echo "MAIN   rc=$rc $s :: $(grep -E 'Error|wrote|sensitivity=' $W/out.log | tail -2 | tr '\n' ' ' | cut -c1-300)"
done
