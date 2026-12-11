#!/bin/bash
# Replays the ci.yml G0 commands on a `git archive HEAD` export. usage (host):
#   bash g0-gates.sh <export dir> <overhead samples.json>
set -u
E2=$1
S=$2
cd "$E2"
export PYTHONPATH=$E2/src
U() { uv run --project /Users/tannt/Work/GIT/Personal/Sources/freecad-buddy --no-sync "$@"; }
emit() { python3 benchmarks/g0/emit_ci_evidence.py --run "$1" --leg 26.3 --green true --tests 30 >/dev/null 2>&1; }
echo "## arch-checks stub legs"
U python benchmarks/runner.py --gate G0 --stub >/dev/null 2>&1; echo "G0 --stub rc=$? (want non-zero)"
U python benchmarks/runner.py --gate G1 --stub >/dev/null 2>&1; echo "G1 --stub rc=$? (want non-zero)"
U python benchmarks/runner.py --gate G3 --stub >/dev/null 2>&1; echo "G3 --stub rc=$? (want 1)"
U python benchmarks/g1/fault-injection/score_grader.py --check >/dev/null 2>&1; echo "score_grader --check rc=$?"
echo "## g0-verdict with the 14.10b container samples (host local/fcb-desktop: report-only)"
emit g0-local
mkdir -p benchmarks/gate-artifacts/g0/g0-local/overhead && cp "$S" benchmarks/gate-artifacts/g0/g0-local/overhead/
out=$(U python benchmarks/runner.py run G0 --run g0-local 2>&1); echo "run G0 rc=$? :: $(echo "$out" | grep '^run G0: wrote')"
U python benchmarks/runner.py ci-check G0 --run g0-local; echo "ci-check rc=$?"
