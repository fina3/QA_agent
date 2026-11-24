# Reproducibility

Every run directory (`artifacts/runs/<run_id>/manifest.json`) records:
- UTC timestamps, run id, git SHA (with `-dirty` flag) and the `git archive` bundle sha256 (Devbox runs);
- seeds: training seed, which is drawn from entropy and printed when not given; scenario data and
  episode seeds (in the manifests); `order_seed`, `baseline_seed`;
- the sha256 of the split manifests, `bug_catalog.yaml`, `requirements.lock`, `package-lock.json` and
  every checkpoint;
- schema versions (env 1, action 1, observation 2, obs_dim 67);
- the environment: Python, torch (`cuda_available`), SB3, Gymnasium, NumPy, platform, Chromium
  version, and the worker `worker_env.json` from each Devbox.

## Reproduce the reported numbers
```bash
git checkout <sha from manifest>     # results in docs/RESULTS.md: e3a8e2d (live sealed run), 141907b+ (final fast runs)
make bootstrap
make train SEED=222 STEPS=150000     # deterministic on the same CPU/library versions; compare checkpoint sha256
.venv/bin/python -m bugscout.cli evaluate --split sealed --executor fast \
   --model artifacts/examples/models/dqn_s222.zip --run-id repro-sealed-fast
ALLOW_NAMESPACE_BILLING=1 .venv/bin/python -m bugscout.cli evaluate --split sealed --executor browser \
   --provider namespace --workers 2 --live --model artifacts/examples/models/dqn_s222.zip
```
The fast adapter is fully deterministic: the same checkpoint and scenario give identical action
choices (`tests/statistical/test_learning_sanity.py`). Browser episodes reproduce the same public
state step by step (parity), but wall-clock latency varies.

## Tracked versions
Python 3.11, torch 2.5.1 (CPU), stable-baselines3 2.4.0, gymnasium 1.0.0, numpy 1.26.4,
playwright 1.49.1 (Chromium 131.0.6778.33), fastapi 0.115.6, React 18.3.1, Vite 5.4.11,
TypeScript 5.6.3, devbox CLI 0.0.214, Devbox image `builtin:default` (Ubuntu 24.04).
