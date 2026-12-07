#!/bin/bash
# Re-run the sealed4 replay verification with neutral screenshot names (leak fixed in 658b914)
# and re-judge the diff-verified claims. Writes *_nn.json next to the originals; nothing is overwritten.
set -euo pipefail
cd "$(dirname "$0")/.."
D=artifacts/runs/sealed4-qa4
PY=".venv/bin/python -I"
$PY scripts/replay_verify.py $D --steps llm/llm_steps.jsonl --out replay_verification_llm_nn.json --workers 3 --seed 2027
$PY scripts/replay_verify.py $D --steps observer/observer_steps.jsonl --out replay_verification_obs_nn.json --workers 3 --seed 2027
$PY scripts/claim_judge.py $D --steps llm/llm_steps.jsonl --only diff --verification replay_verification_llm_nn.json --out claim_judgement_B_nn.json
$PY scripts/claim_judge.py $D --steps observer/observer_steps.jsonl --only diff --verification replay_verification_obs_nn.json --out claim_judgement_D_nn.json
echo ALL_DONE
