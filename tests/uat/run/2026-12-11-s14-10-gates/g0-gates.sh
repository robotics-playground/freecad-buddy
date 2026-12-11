#!/bin/bash
# Replays the ci.yml G0 commands (arch-checks stub legs, g0-verdict) on a `git archive HEAD`
# export, as CI runs them. usage (host): bash g0-gates.sh <export dir> <impl run dir>
set -u
E2=$1
R=$2
cd "$E2"
export PYTHONPATH=$E2/src
U() { uv run --project /Users/tannt/Work/GIT/Personal/Sources/freecad-buddy --no-sync "$@"; }
emit() { python3 benchmarks/g0/emit_ci_evidence.py --run "$1" --leg 26.3 --green true --tests 30 >/dev/null 2>&1; }
samples() { mkdir -p "benchmarks/gate-artifacts/g0/$1/overhead" && cp "$2" "benchmarks/gate-artifacts/g0/$1/overhead/"; }

echo "## arch-checks stub legs"
U python benchmarks/runner.py --gate G0 --stub >/dev/null 2>&1; echo "G0 --stub rc=$? (want non-zero)"
U python benchmarks/runner.py --gate G1 --stub >/dev/null 2>&1; echo "G1 --stub rc=$? (want non-zero)"
U python benchmarks/runner.py --gate G3 --stub >/dev/null 2>&1; echo "G3 --stub rc=$? (want 1)"
U python benchmarks/g1/fault-injection/score_grader.py --check >/dev/null 2>&1; echo "score_grader --check rc=$?"

echo "## g0-verdict, CI-equivalent samples (conda 26.3/py3.11 container)"
emit ci-local; samples ci-local "$R/conda-ci/overhead/samples.json"
out=$(U python benchmarks/runner.py run G0 --run ci-local 2>&1); echo "run G0 rc=$? :: $(echo "$out" | grep '^run G0: wrote')"
U python benchmarks/runner.py ci-check G0 --run ci-local; echo "ci-check rc=$?"

echo "## g0-verdict, samples artifact missing (measurement failed), budget null"
emit ci-nosamples; U python benchmarks/runner.py run G0 --run ci-nosamples >/dev/null 2>&1
U python benchmarks/runner.py ci-check G0 --run ci-nosamples; echo "ci-check rc=$?"

echo "## temporary budget_ms: 20 in this export copy only"
sed -i '' 's/^budget_ms: null/budget_ms: 20/' benchmarks/overhead/budget.yaml
grep '^budget_ms' benchmarks/overhead/budget.yaml
for RUN in local-normal local-slow; do
  emit $RUN; samples $RUN "$R/local/$RUN/overhead/samples.json"
  U python benchmarks/runner.py run G0 --run $RUN >/dev/null 2>&1
  U python benchmarks/runner.py ci-check G0 --run $RUN; echo "ci-check $RUN rc=$?"
done
U python benchmarks/runner.py ci-check G0 --run ci-nosamples; echo "ci-check nosamples with fixed budget rc=$?"
