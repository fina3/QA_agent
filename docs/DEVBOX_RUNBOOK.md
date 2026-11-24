# Namespace Devbox runbook

Verified against **devbox CLI 0.0.214** on this account (tenant from `devbox auth check`).

## Capabilities checked (`devbox --help`, `create/exec/expire/upload/download/list --help`)
| need | supported mechanism |
|---|---|
| create | `devbox create --name --ephemeral --size s --image builtin:default --platform linux --no_checkout --auto_stop_idle_timeout 30m --purpose ...` (~8 s) |
| run commands | `devbox exec NAME -- bash -lc '<quoted argv>'` (stdout returned; **stdin not forwarded**) |
| file transfer | `devbox upload` / `devbox download` over SFTP (`--force --mkdir`) |
| teardown | `devbox expire NAME --force` (without `--force` it needs a TTY) |
| inventory | `devbox list -o json` |

Account-specific findings:
- **No TTL flag.** TTLs are enforced by the coordinator: a per-box deadline watchdog, plus
  `--auto_stop_idle_timeout`, `finally` and signal/atexit expiry.
- The `builtin:agents` image named in the brief does not exist here. Linux images are
  `builtin:default` (Ubuntu 24.04, `uv`, passwordless sudo) plus custom images.
- The image sets `UV_PYTHON_INSTALL_DIR=/usr/local/uv/python` (root-owned); bootstrap overrides it.
- The sandbox proxy breaks the CLI's gRPC TLS: run devbox commands outside the Claude Code sandbox.
- Linux desktop-control commands were not used. Playwright runs headless inside the box.

## Worker bootstrap (`scripts/bootstrap_worker.sh`, ~45 s on size S)
Code bundle = `git archive HEAD` (sha recorded) → uv venv (Python 3.11) → `torch==2.5.1+cpu` from
the PyTorch CPU index → the rest of `requirements.lock` → `playwright install --with-deps chromium`
→ `worker_env.json` (Python, torch, `cuda_available=false`, Chromium version).

## Running
```bash
devbox login                                   # once
make eval-devbox                               # dry run (LocalProvider, no billing)
ALLOW_NAMESPACE_BILLING=1 make eval-devbox LIVE=1 WORKERS=2 MODEL=artifacts/models/best.zip
ALLOW_NAMESPACE_BILLING=1 .venv/bin/python -m bugscout.cli demo --provider namespace --live \
    --split sealed --scenario-index 35         # one streamed episode for the dashboard
```
Caps (`configs/devbox.yaml`): 2 parallel workers (hard limit 4), TTL 60 min, worker timeout 20 min,
run timeout 60 min, 1 retry for transient failures only.

## Teardown and orphan reaping
Each created name (`bugscout-<run6>-<idx>-a<attempt>`) is appended to `artifacts/devbox_ledger.jsonl`.
`bugscout devboxes cleanup-owned --older-than 2h` (dry run by default; `--yes` acts) expires only
boxes that both match the `bugscout-` pattern **and** appear in the ledger.

Before and after every run:
```bash
devbox list -o json | python3 -c "import json,sys;print([b['name'] for b in json.load(sys.stdin) if b['name'].startswith('bugscout')])"
```
State at hand-off: `[]`.
