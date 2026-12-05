#!/bin/bash
# QA-team study, end to end (configs/team_plan.yaml).
# usage: scripts/run_team.sh SPLIT EPISODES RUN_ID [BUDGET]
set -euo pipefail
cd "$(dirname "$0")/.."
SPLIT=$1; N=$2; RUN=$3; BUDGET=${4:-60}
D=artifacts/runs/$RUN
PY=".venv/bin/python -I"
$PY scripts/team_eval.py --split "$SPLIT" --episodes "$N" --budget "$BUDGET" --run-id "$RUN"
$PY scripts/team_verify.py $D --workers 4 --seed 2029
for C in solo swarm planned; do
  $PY scripts/claim_judge.py $D --steps team_claims_$C.jsonl --out claim_judgement_${C}_raw.json
  $PY scripts/claim_judge.py $D --steps team_claims_$C.jsonl --only diff --verification team_verification_$C.json \
      --out claim_judgement_$C.json
done
$PY scripts/team_metrics.py $D
echo ALL_DONE
