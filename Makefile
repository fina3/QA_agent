# BugScout make targets. CPU only. Browser targets need local port binding + Playwright Chromium.
PY      ?= .venv/bin/python
SEED    ?=
STEPS   ?= 60000
MODEL   ?= artifacts/models/best.zip
WORKERS ?= 2
export CUDA_VISIBLE_DEVICES :=
export OMP_NUM_THREADS := 2

.PHONY: bootstrap frontend lint test test-browser test-parity reachability smoke train-smoke train \
        eval-local eval-sealed-fast eval-sealed2-fast eval-sealed3-fast eval-sealed4-fast eval-sealed5-fast eval-devbox demo dashboard cleanup

bootstrap:            ## create .venv, install pinned deps + Chromium, build the frontend if npm exists
	python3.11 -m venv .venv
	$(PY) -m pip install -q --upgrade pip
	$(PY) -m pip install -q -r requirements.lock
	$(PY) -m pip install -q --no-deps -e .
	$(PY) -m playwright install chromium
	@if command -v npm >/dev/null; then cd app/frontend && npm ci --no-audit --no-fund && npm run build; \
	  else echo "npm not found: using the committed app/frontend/dist build"; fi

frontend:             ## frontend type check (tsc strict + no unused) and production build
	cd app/frontend && npm ci --no-audit --no-fund && npm run lint && npm run build

lint:
	$(PY) -m ruff check .
	$(PY) -m mypy bugscout app/backend
	@if [ -d app/frontend/node_modules ]; then cd app/frontend && npm run lint; fi

test:                 ## unit + integration + orchestration + statistical (no browser)
	$(PY) -m pytest -q -p no:warnings tests/unit tests/integration tests/orchestration tests/statistical

test-browser:         ## Playwright E2E + browser-only reachability (real Chromium)
	$(PY) -m pytest -q -p no:warnings -m browser tests/browser

test-parity:          ## fast vs browser adapter on 100 deterministic action sequences
	PARITY_SEQUENCES=100 $(PY) -m pytest -q -p no:warnings -m browser tests/parity

reachability:         ## red/green witness for every template in every split
	$(PY) -m bugscout.cli suite validate --split train
	$(PY) -m bugscout.cli suite validate --split validation
	$(PY) -m bugscout.cli suite validate --split sealed
	$(PY) -m bugscout.cli suite validate --split sealed2
	$(PY) -m bugscout.cli suite validate --split sealed3
	$(PY) -m bugscout.cli suite validate --split sealed4
	$(PY) -m bugscout.cli suite validate --split sealed5

smoke:                ## unit tests, 5k-step CPU training, 2 real-browser episodes per policy
	$(PY) -m pytest -q -p no:warnings tests/unit -x
	$(PY) -m bugscout.cli train --seed 111 --steps 5000
	$(PY) -m bugscout.cli evaluate --policy random --policy heuristic --split validation --episodes 2 --executor browser

train-smoke:
	$(PY) -m bugscout.cli train --seed $(or $(SEED),111) --steps 5000

train:                ## SEED unset -> drawn from system entropy and recorded in the run manifest
	$(PY) -m bugscout.cli train $(if $(SEED),--seed $(SEED),) --steps $(STEPS)

eval-local:           ## validation split, fast simulator, all four policies
	$(PY) -m bugscout.cli evaluate --split validation --executor fast --model $(MODEL)

eval-sealed-fast:
	$(PY) -m bugscout.cli evaluate --split sealed --executor fast --model $(MODEL)

eval-sealed2-fast:    ## second held-out split (B21-B28); only once policies are frozen
	$(PY) -m bugscout.cli evaluate --split sealed2 --executor fast --model $(MODEL)

eval-sealed3-fast:    ## third held-out split (B29-B36); only once policies are frozen
	$(PY) -m bugscout.cli evaluate --split sealed3 --executor fast --model $(MODEL)

eval-sealed4-fast:    ## fourth held-out split (B37-B44); only once policies are frozen
	$(PY) -m bugscout.cli evaluate --split sealed4 --executor fast --model $(MODEL)

eval-sealed5-fast:    ## fifth held-out split (B45-B52); only once policies are frozen
	$(PY) -m bugscout.cli evaluate --split sealed5 --executor fast --model $(MODEL)

eval-devbox:          ## DRY RUN (LocalProvider) unless LIVE=1 and ALLOW_NAMESPACE_BILLING=1
	$(PY) -m bugscout.cli evaluate --split $(or $(SPLIT),sealed2) --executor browser --provider namespace --workers $(WORKERS) \
	  --model $(MODEL) $(if $(LIVE),--live,)

demo:                 ## one live real-browser episode streamed to the dashboard
	$(PY) -m bugscout.cli demo --model $(MODEL)

dashboard:
	$(PY) -m bugscout.cli dashboard --port 8050

cleanup:              ## list owned bugscout-* devboxes older than 2h; YES=1 expires them
	$(PY) -m bugscout.cli devboxes cleanup-owned --older-than 2h $(if $(YES),--yes,)
