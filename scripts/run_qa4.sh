#!/bin/bash
# Four-condition QA study, end to end (configs/sealed4_plan.yaml).
# usage: scripts/run_qa4.sh SPLIT EPISODES RUN_ID
set -euo pipefail
cd "$(dirname "$0")/.."
SPLIT=$1; N=$2; RUN=$3
D=artifacts/runs/$RUN
PY=".venv/bin/python -I"
$PY scripts/qa_eval.py --split "$SPLIT" --episodes "$N" --run-id "$RUN"
$PY scripts/replay_verify.py $D --steps llm/llm_steps.jsonl --out replay_verification_llm.json --workers 3 --seed 2027
$PY scripts/replay_verify.py $D --steps observer/observer_steps.jsonl --out replay_verification_obs.json --workers 3 --seed 2027
touch $D/rule_observer/hybrid_obs.jsonl
$PY scripts/claim_judge.py $D --steps rule_observer/hybrid_obs.jsonl --out claim_judgement_A.json
$PY scripts/claim_judge.py $D --steps llm/llm_steps.jsonl --out claim_judgement_Braw.json
$PY scripts/claim_judge.py $D --steps llm/llm_steps.jsonl --only diff --verification replay_verification_llm.json --out claim_judgement_B.json
$PY scripts/claim_judge.py $D --steps observer/observer_steps.jsonl --out claim_judgement_C.json
$PY scripts/claim_judge.py $D --steps observer/observer_steps.jsonl --only diff --verification replay_verification_obs.json --out claim_judgement_D.json
$PY scripts/qa_conditions.py $D
echo ALL_DONE
