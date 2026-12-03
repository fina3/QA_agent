# Roadmap (agreed 2026-12-03)

1. **Now: sealed4 four-condition study** (`configs/sealed4_plan.yaml`).
   - Conditions:
     - A: hybrid driver + rule observer;
     - B: LLM driver + LLM observer + replay;
     - C: hybrid driver + LLM observer;
     - D: hybrid driver + LLM observer + replay.
   - Phase 6, coordinated parallel Devboxes, needs explicit billing approval
     (`--live` and `ALLOW_NAMESPACE_BILLING=1`).
2. **Next: an autonomous QA team for any website.**
   - Pieces:
     - a planner LLM maps the site and generates specialised checklists;
     - general computer-use workers (not the 18 fixed actions), one mission each, in parallel;
     - verification without a reference build (behavioural expectations, invariants, independent replay);
     - a unified report.
   - First experiment, at the same total action budget:
     - Baseline A: 1 computer-use agent, "find bugs";
     - Baseline B: 4 computer-use agents with the same general instruction;
     - Planned: 1 planner writes 4 specialised checklists for 4 agents.
   - Metrics: unique bugs, coverage, duplicate work, time, inference cost.
   - Build it on TaskFlow first (scorable via planted bugs), then move to an unfamiliar app.
