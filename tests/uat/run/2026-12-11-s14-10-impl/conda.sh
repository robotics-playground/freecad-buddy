#!/bin/bash
# Throwaway conda leg mirroring ci.yml headless (freecad 26.3, python 3.11), run in
# mambaorg/micromamba with this folder mounted at /out:
#   docker run --rm -v <this folder>:/out mambaorg/micromamba:<tag> bash /out/conda.sh
set -u
micromamba create -y -n fc -c conda-forge python=3.11 freecad=26.3 > /out/conda-create.log 2>&1 || { echo "create failed" >> /out/conda-create.log; exit 1; }
mkdir -p /tmp/w && cd /tmp/w && tar -xzf /out/tree.tgz
micromamba run -n fc python -m pip install --no-deps -e . > /out/conda-pip.log 2>&1
micromamba run -n fc python -m pip install "trimesh==4.*" "lib3mf==2.*" pyyaml >> /out/conda-pip.log 2>&1
# The ci.yml step, verbatim apart from the run id.
micromamba run -n fc bash -c 'PYTHONPATH="$(python -c "import sys; print(sys.prefix)")/lib" python benchmarks/overhead/measure_overhead.py --run ci-conda --host ci.yml/headless' > /out/conda-measure.log 2>&1
echo "rc=$?" >> /out/conda-measure.log
mkdir -p /out/conda-ci && cp -r benchmarks/gate-artifacts/g0/ci-conda/overhead /out/conda-ci/ 2>/dev/null
# The guarded in-FreeCAD scripts run as __main__ with this env's Python.
for s in benchmarks/g0/export-fault-injection/score_export_verify.py \
         benchmarks/g0/fault-injection/score_verify_shape.py \
         benchmarks/g0/collect_evidence_infc.py; do
  args=""
  case $s in *collect_evidence*) args="--run conda-probe";; esac
  micromamba run -n fc bash -c "PYTHONPATH=\"\$(python -c 'import sys; print(sys.prefix)')/lib\" timeout 900 python $s $args" > /out/conda-main.log.tmp 2>&1
  echo "MAIN rc=$? $s :: $(grep -E 'Error|wrote|sensitivity=' /out/conda-main.log.tmp | tail -3 | tr '\n' ' ' | cut -c1-400)" >> /out/conda-main.log
done
rm -f /out/conda-main.log.tmp
echo done >> /out/conda-main.log
