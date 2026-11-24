# Security and data handling

- **Targets.** Only the local TaskFlow app. No production systems, third-party sites or real accounts.
  All task data is synthetic (`app/backend/seed.py`, public test corpus in `bugscout/rl/actions.py`).
- **Network.** TaskFlow binds `127.0.0.1` inside each Devbox; nothing is exposed with `devbox url`.
  Playwright routes abort every request outside the TaskFlow origin (tested in `tests/browser/test_e2e.py`).
- **Control plane.** Reset, mutation install and snapshot are on a *separate* port, never mounted on the
  public routes. They require a per-run random token (`X-Control-Token`, compared in constant time,
  never logged) and fail closed on unknown bug IDs.
- **Policy isolation.** Policies get a 67-float observation and a validity mask only; they can choose
  only among 18 enum actions. There is no shell, no URL navigation and no free text from the policy.
  `tests/unit/test_boundaries.py` checks (by AST) that `bugscout.rl` never imports the mutation engine
  or reads the catalog, and that the oracle never imports app code.
- **Secrets in this prototype.** The sealed manifest and bug catalog live in-repo for reproducibility.
  The training code path refuses the sealed split (`SealedSplitError`), and `SealedBugs` never
  reveals contents through repr/str. A production setup should keep `configs/splits/sealed_eval.yaml`
  outside the repo.
- **UI behaviour flags.** Frontend defects are delivered as behaviour flags in `/app-config.js`
  (`escCloses`, `toastFromResponse`, `wrapTitles`). These name behaviours, not bug IDs. The policy
  never reads page JavaScript; the browser adapter reads an allow-listed DOM summary.
- **Devbox credentials.** The Namespace session belongs to the coordinator only; workers never
  receive it. Subprocesses use `shell=False` argv arrays with `shlex`-quoted remote scripts, and logs
  pass through `redact()`. Devbox names are validated against `^bugscout-[a-z0-9-]{1,48}$`.
- **Cost controls.** Live runs need `--live` **and** `ALLOW_NAMESPACE_BILLING=1`. Hard caps: 4 live
  boxes, a TTL watchdog, `finally`/signal/atexit expiry, plus a ledger-based reaper.
- **Retention.** Traces are saved only for episodes with findings or harness errors. They contain
  synthetic data only, and `artifacts/` is gitignored except curated `artifacts/examples`.
