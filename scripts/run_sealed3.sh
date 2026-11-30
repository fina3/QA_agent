#!/bin/bash
# The pre-registered sealed3 evaluation (configs/sealed3_plan.yaml), end to end. Run once.
set -euo pipefail
cd "$(dirname "$0")/.."
RUN=sealed3-llm-v3
D=artifacts/runs/$RUN
PY=".venv/bin/python -I"
$PY scripts/llm_pilot.py --split sealed3 --episodes 40 --policies llm,hybrid,heuristic,random --prompt-version v3 --run-id $RUN
$PY scripts/replay_verify.py $D --model sonnet --workers 3 --seed 2027
$PY scripts/claim_judge.py $D --out claim_judgement.json
$PY scripts/claim_judge.py $D --only diff --out claim_judgement_diff.json
$PY scripts/claim_judge.py $D --only solo --out claim_judgement_solo.json
$PY scripts/claim_bootstrap.py $D/claim_judgement.json $D/claim_judgement_diff.json > $D/bootstrap_raw_vs_diff.json
$PY scripts/claim_bootstrap.py $D/claim_judgement.json $D/claim_judgement_solo.json > $D/bootstrap_raw_vs_solo.json
echo ALL_DONE
