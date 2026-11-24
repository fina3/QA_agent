#!/usr/bin/env bash
# Prepare a clean Linux Devbox (or any Ubuntu host) to run BugScout browser episodes.
# Idempotent. CPU-only torch. Records versions to worker_env.json.
set -euo pipefail
cd "$(dirname "$0")/.."
export UV_PYTHON_INSTALL_DIR="$HOME/.uv-python"  # image default (/usr/local/uv) is root-owned
if [ ! -x .venv/bin/python ]; then
  uv venv --python 3.11 .venv
fi
# torch from the CPU-only index (no CUDA wheels), then the rest of the lock
uv pip install --python .venv/bin/python --index-url https://download.pytorch.org/whl/cpu "torch==2.5.1+cpu"
grep -v -E '^(torch==|-e |bugscout)' requirements.lock > /tmp/req-notorch.txt
uv pip install --python .venv/bin/python -r /tmp/req-notorch.txt
uv pip install --python .venv/bin/python --no-deps -e .
.venv/bin/python -m playwright install --with-deps chromium >/tmp/playwright-install.log 2>&1 || {
  tail -20 /tmp/playwright-install.log; exit 1; }
.venv/bin/python - <<'PY'
import json, platform, sys, torch, playwright, stable_baselines3, gymnasium
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); v = b.version; b.close()
info = {"python": sys.version.split()[0], "platform": platform.platform(), "torch": torch.__version__,
        "cuda_available": torch.cuda.is_available(), "sb3": stable_baselines3.__version__,
        "gymnasium": gymnasium.__version__, "chromium": v}
open("worker_env.json", "w").write(json.dumps(info, indent=1)); print(json.dumps(info))
PY
