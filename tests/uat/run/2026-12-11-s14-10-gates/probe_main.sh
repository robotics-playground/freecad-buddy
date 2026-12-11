#!/bin/sh
# Runs each in-FreeCAD scorer/collector as __main__ with the container's FreeCAD Python (fcb-py),
# once on the base tree (53b7efe0) and once on the story head, and records the exit code and the
# first NameError. usage (host):
#   docker exec -u cua fcb-desktop sh /repo/tests/uat/run/2026-12-11-s14-10-gates/probe_main.sh
G=/repo/tests/uat/run/2026-12-11-s14-10-gates
for label in base head; do
  W=/tmp/fcb-1410-probe/$label
  rm -rf $W && mkdir -p $W/home && cd $W && tar -xf $G/$label.tar
  export HOME=$W/home FREECAD_USER_HOME=$W/home FREECAD_BUDDY_WORKDIR=$W/workdir
  for s in benchmarks/g0/export-fault-injection/score_export_verify.py \
           benchmarks/g0/fault-injection/score_verify_shape.py \
           benchmarks/g0/render-fault-injection/score_render_tone.py \
           benchmarks/g0/collect_evidence_infc.py \
           benchmarks/g2/fault-injection/score_g2_infc.py; do
    args=""
    case $s in *collect_evidence*) args="--run probe";; esac
    timeout 900 fcb-py -u $W/$s $args > $W/out.log 2>&1; rc=$?
    echo "$label rc=$rc $s :: $(grep -E 'NameError|wrote|sensitivity=' $W/out.log | head -2 | tr '\n' ' ' | cut -c1-240)"
  done
done
rm -rf /tmp/fcb-1410-probe
