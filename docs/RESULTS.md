# Results and conclusions (2026-11-24)

> **Update (2026-12-04, section 0e, pre-registered, fresh blind split sealed4):** hybrid exploration, an
> LLM observer and replay verification together beat an end-to-end LLM tester: more correct bug reports
> per scenario (+0.43, CI [+0.18, +0.68]) at 93% precision and lower cost. The frozen rule oracle still
> had the best recall at zero LLM cost; the LLM observer added +6.5 pts of recall on top of it.

> **Update (2026-11-30, section 0d, pre-registered, fresh blind split sealed3):** replay verification
> against a known-good build raised the LLM tester's claim precision from 23.5% to 73.5% (CI +41 to +62
> points) without losing any correctly named bug. On defects/100, hybrid still beat the LLM tester
> (3.86 vs 3.07, CI [-1.50, -0.07]).

> **Update (v2, section 0):** a checklist + state-graph exploration hybrid beat the checklist on a
> fresh, independently authored held-out set in real Chromium: +0.36 defects/100 actions,
> 95% CI [+0.07, +0.71]. The DQN finding below still stands.

**One-line verdict:** the system works end to end. On real Chromium on Namespace Devboxes, with
unseen bug templates, the trained DQN did **not** beat the fixed heuristic checklist or the
coverage-guided baseline, and was statistically indistinguishable from random-valid.
This is a measured negative result for the learning component, not for the infrastructure.

All numbers below come from files under `artifacts/runs/` (paths given). Prediction window for
every episode: *using the public UI state of a freshly seeded TaskFlow at episode start, a policy
gets 35 actions starting at reset*.

## 0f. QA team study: planner + specialised checklists vs 1 agent vs 4 generic agents, sealed5 (2026-12-05, PRE-REGISTERED)

Plan frozen in `configs/team_plan.yaml` (code 14d93bf) before the blind split sealed5 (B45–B52) was merged.
Run `artifacts/runs/sealed5-team` (`scripts/run_team.sh sealed5 24 sealed5-team 60`), 24 scenarios (3 clean),
60 browser actions per scenario in every condition, Claude sonnet via `claude -p`, verifier with neutral
screenshot names. Evidence: `artifacts/examples/sealed5_team/`. Prediction window: *using the public UI of a
freshly seeded TaskFlow at reset, each condition gets 60 actions in total starting at reset*.

| metric | solo (1×60) | swarm (4×15, same instruction) | planned (8 map + 4×13, checklists) |
|---|---|---|---|
| verified bugs (24 scenarios, 47 injected) | 20 | **26** | 22 |
| verified bugs per scenario | 0.83 | **1.08** | 0.92 |
| recall | 0.43 | **0.55** | 0.47 |
| precision (supported / distinct judged claims) | 0.80 | 0.84 | 0.76 |
| same bug reported by ≥ 2 workers | – | 17 | 0 |
| distinct controls touched (mean) | 25.5 | 18.9 | **26.0** |
| share of controls touched by ≥ 2 workers | – | 0.68 | **0.23** |
| wall clock per scenario (mean) | 300 s | **95 s** | 123 s |
| median time to first verified bug | 68 s | **32 s** | 73 s |
| verified bugs per hour of wall clock | 10.0 | **41.3** | 26.9 |
| API-equivalent USD: workers + verifier | 110.6 + 16.9 | 106.4 + 31.6 | 110.5 + 20.2 |
| USD per verified bug | 6.38 | **5.31** | 5.94 |
| worker errors / failed actions | 0 / 0 | 0 / 0 | 0 / 0 |

Hypotheses (paired bootstrap over scenarios, 2000 resamples, seed 2026):

| | point | 95% CI | outcome |
|---|---|---|---|
| H1 (primary) planned > swarm, verified bugs/scenario | −0.17 | [−0.50, +0.17] | **not supported** (point estimate favours swarm) |
| H2 planned > solo | +0.08 | [−0.21, +0.42] | not supported |
| H3 swarm vs solo (two-sided) | +0.25 | [+0.04, +0.50] | **swarm beats solo** |
| H4 planned < swarm on control overlap | −0.45 | [−0.50, −0.39] | **supported** |
| (secondary) coverage planned − swarm | +7.1 controls | [+6.2, +8.0] | planned covers more |

Reading:
- The planner does what it is asked to do: workers split the app (overlap 0.23 vs 0.68), cover more controls and
  never report the same bug twice. **That did not turn into more bugs.** The four generic agents found the most,
  probably because the same easy bugs are found by several of them (17 duplicate reports) while extra runs give
  extra chances at the bugs that are hard to trigger; the checklists also spend 8 of the 60 actions on mapping.
- Each condition missed bugs the others found (per-scenario table in `TEAM_RESULTS.md`): planned alone found B45+B52
  in sealed5-012 and B46 in sealed5-030; swarm alone found B51 in sealed5-032. None found anything in sealed5-009,
  -035 or -037.
- Splitting the budget over 4 parallel agents is the clear practical win: about 3× faster wall clock and 4× the
  verified bugs per hour, at the same token cost.
- The verifier dropped no real bug: raw and diff-verified judgements name the same 20/26/22 bugs. Most claims were
  YES/YES on both builds (148/302/163 of 225/449/276), i.e. behaviour of the app, not of an injected bug; that
  filter is what keeps precision near 0.8.

Limitations: 24 scenarios, one seed per condition; judge noise is about ±1 claim between reruns; bugs present in both
builds (e.g. the stale-badges bug U0) cannot be diff-verified; workers have separate app instances (no hand-offs).
Timings exclude the ~3.5 h the Mac spent asleep (monotonic clock). sealed5 is now used; a new claim needs sealed6.

## 0e. Four-condition QA study on a fresh blind split, sealed4 (2026-12-04, PRE-REGISTERED)

> **Caveat added 2026-12-04:** the replay verifier's screenshot file names ended in `_sut`/`_ref`, which
> revealed the build under test despite the X/Y labels (docs/EVALUATION_PROTOCOL.md). Diff-verified
> numbers in this section may be biased in an unknown direction; fixed in 658b914.
> **Re-checked 2026-12-06** with neutral names (`scripts/reverify_sealed4.sh`, same claims, same seed): B 23 → 24
> verified bugs (gained B38 in sealed4-023), D 40 → 40, no bug lost; diff-verified claims 26 → 27 and 53 → 53. The leak
> did not change the §0e conclusions. Files: `artifacts/examples/sealed4/*_nn.json`. sealed3 (§0d) was not re-checked.

**Setup.**
- **Plan:** `configs/sealed4_plan.yaml`, committed in 2977040; the code was frozen at 40a944a, before the templates were merged.
- **Templates:** B37–B44 and the `sealed4` split (40 scenarios, 4 of them clean, seed 8191) were written by an independent
  agent in its own worktree (df00029).
- **Conditions:**
  - A: hybrid drives; a frozen copy of the rule oracle, taken before B37–B44 existed, reports.
  - B: the LLM tester v3 drives and reports; claims are diff-verified by replay.
  - C: hybrid drives; the LLM observer reports.
  - D: as C, with replay diff-verification.
- **Pairing:** A, C and D share one hybrid run, so the comparison is on identical actions.
- **Execution:** real Chromium, run locally. Run `sealed4-qa4`; evidence is in `artifacts/examples/sealed4/`.

| metric | A rules | B LLM-driven + replay | C hybrid + LLM observer | D hybrid + LLM observer + replay |
|---|---|---|---|---|
| bugs triggered / 100 driver actions (oracle) | 4.36 | 3.21 | 4.36 | 4.36 |
| correct reports / 100 driver actions | **3.29** | 1.64 | 2.86 | 2.86 |
| precision (judged) | 53% | **92%** | 25% | **93%** |
| recall (injected bugs correctly reported) | **43%** (46/107) | 21% (23/107) | 37% (40/107) | 37% (40/107) |
| distinct claims | 87 | 25 | 160 | 43 |
| mean driver actions to first correct report | **15.3** | 21.8 | 22.5 | 22.5 |
| LLM calls (incl. verifier) | 0 | 1,549 | 1,400 | 1,596 |
| API-equivalent USD (subscription, not billed) | 0 | 142.8 | 131.9 | 146.9 |
| USD per correct report | 0 | 6.21 | 3.30 | 3.67 |
| correct reports per hour (incl. LLM, replay, verifier) | 533 | 8.0 | 19.4 | 17.0 |
| replay actions (separate from the budget) | 0 | 2,120 | 0 | 2,014 |

B's raw, unverified claims had 16.6% precision and 22.4% recall, so replay cost B one correctly named bug and D none.

**Hypotheses.** All four were supported. Each test is a paired bootstrap over 40 scenarios.

- **H1 (exploration):** hybrid triggers more bugs than the LLM driver: +1.14 per 100 actions, CI [+0.50, +1.79], W/L/T 16/2/22.
  Hybrid also beat the checklist (+0.50, CI [+0.07, +1.00]) and random (+2.07).
- **H2 (semantic detection):** the LLM observer adds bugs the frozen rules miss. Recall of A or C minus recall of A is
  +6.5 pts, CI [+2.7, +10.9]. The observer alone caught 7 bug instances the rules missed, and the rules alone caught
  13 the observer missed.
- **H3 (replay):** precision D − C is +68 pts, CI [+61, +76], with a recall change of 0.0.
- **H4 (combined vs end-to-end):** D produces more correct reports per scenario than B: +0.43, CI [+0.18, +0.68].
  It is also cheaper (USD 3.67 vs 6.21 per correct report) and faster (17 vs 8 correct reports per hour).

**Reading.**
- **Splitting the roles worked.** Hybrid explores better than the LLM, and an LLM watching hybrid reports more real
  bugs than an LLM driving. With replay, more than 9 in 10 of its reports are correct.
- **The cheapest reporter was also the most complete.** The frozen rules (A) had the highest recall and the fastest
  first report, at no LLM cost. They were written for B01–B36, and their general contracts carried over to most new
  bugs. The LLM observer's value is the extra 6.5 pts of recall, from bugs the rules could not express.
- **Nobody found B37.** B43 was found mostly by random (6/15).

**Caveats.**
1. **Git-context leak, found after the run.** `claude -p` was started inside the repo, so the CLI put recent commit
   titles into the model's context. One title names the native bug U0, and several tester replies say they saw it.
   - No commit title describes B37–B44, and no reply cites ids, the catalog or config files.
   - In 7 of about 2,800 calls the model used extra tool turns; what it read is not logged.
   - Planted-bug results stand. **LLM-side unplanted/U0 counts in sealed3 and sealed4 are contaminated.**
   - The original U0 discovery (2026-11-26) predates any commit mentioning it.
   - Fix for the next study: run the CLI from a directory outside any git repo.
2. **Harness text error.** The action description says OPEN_BOARD "keeps search/filter", but the app clears them.
   - This produced about 111 observer notes on OPEN_BOARD steps and many "Board clears my search" claims.
   - Replay rejected all of them, because both builds behave the same way. They still lower C's raw precision.
   - Fix in the next study.
3. **Judge noise.** Precision and recall come from an LLM judge, which varies by about one claim between reruns.
   A's claims are rule-violation texts. Its 53% precision is mostly U0 and duplicate wordings, which the strict
   judge counts as unsupported.
4. **One lost observation.** One observer call hung and was killed by hand (see the run log). That observation was lost.

## 0d. Replay-verified LLM tester on a fresh blind split, sealed3 (2026-11-30, PRE-REGISTERED)

> **Caveat added 2026-12-04:** the replay verifier's screenshot file names ended in `_sut`/`_ref`, which
> revealed the build under test despite the X/Y labels (docs/EVALUATION_PROTOCOL.md). Diff-verified
> numbers in this section may be biased in an unknown direction; fixed in 658b914.

**Setup.** The plan is `configs/sealed3_plan.yaml`. It was committed in 1e07796, with the tester and verifier frozen at
ae9742d, before the new templates entered the repo.

- **New templates:** an independent agent wrote B29–B36 and the `sealed3` split in its own git worktree (b940534):
  40 scenarios, 4 of them clean, generator seed 7331, sha256 `663cfcbe…076e`. It was merged without its contents being read.
- **Tester:** the LLM tester v3 (sonnet), with
  - the v2 abstention prompt;
  - the full CSV, up to 60 lines;
  - the tasks each action touched, named by visible title.
- **Comparators:** hybrid, heuristic and random.
- **Conditions:** real Chromium, run locally, 35 actions per episode, the same scenarios and the same oracle for
  every policy.
- **Verifier:** after the run, `scripts/replay_verify.py` replays the tester's actions on the build under test and on
  the reference build with no mutations. A fresh model judges each claim against both builds, labelled X/Y in random
  order. Bug ids, the catalog and the oracle are never used.
- **Judge:** `scripts/claim_judge.py` scores the raw and verified claim sets against the sealed3 catalog.

Run `sealed3-llm-v3`; evidence is in `artifacts/examples/sealed3/`. The manifest's `-dirty` git sha comes from the
run script, which was still uncommitted at launch; it was committed unchanged as 13ac9da.

**H1 (primary): replay verification makes the tester's bug reports trustworthy. CONFIRMED.**

| claims | distinct claims | judged precision | injected bugs correctly named |
|---|---|---|---|
| raw (all `suspected_bug`) | 179 | 23.5% | 26 / 115 |
| **diff-verified** (bug shows on the build under test, not on the reference) | **49** | **73.5%** | **26 / 115** |
| solo-verified (bug shows on the build under test; reference ignored) | 150 | 24.7% | 24 / 115 |

- Precision rose by +50.0 points, 95% CI [+40.8, +61.7] (paired bootstrap over scenarios).
- Claim recall changed by +0.0, CI [0, 0]: the filter removed no correctly named bug.
- The 4 clean scenarios had 0 diff-verified claims.
- Without the reference build, verification does nothing. The verifier confirms almost every claim on the build
  under test alone (273 of 331).
- Most of the 13 diff-verified claims the judge marked unsupported are of two kinds:
  - **verifier mistakes:** title truncation at 200 characters, which both builds do;
  - **side effects of injected bugs** that the strict judge did not credit: stale activity entries next to the
    B31 cache bug, and an unrequested tag.
- Correctly named bugs:
  - B31 (stale cached board) in 25 claims;
  - B29 (edits strip non-ASCII) in 5;
  - B33 (export clips titles) in 5;
  - B32 (quotes rejected) in 1.

**H2 (primary): the LLM tester vs hybrid on oracle-verified defects/100. HYBRID BETTER.**

| policy | defects / 100 actions | recall |
|---|---|---|
| hybrid | 3.86 | 54 / 115 |
| heuristic | 3.64 | 51 / 115 |
| random | 3.57 | 50 / 115 |
| llm (v3) | 3.07 | 43 / 115 |

- llm vs hybrid: −0.79, CI [−1.50, −0.07], so hybrid is better.
- llm vs heuristic: −0.57, inconclusive.
- llm vs random: −0.50, inconclusive.
- hybrid vs heuristic: +0.21, inconclusive.

Where the LLM is weak:
- B36, toast left after Escape: 10/16 for the LLM, 16/16 for hybrid.
- B32, quotes rejected: 1/11. It almost never types a quote, and random does best here at 9/11.

B30 (undo-all) and B35 (form-state priority) were found by nobody, apart from random once each.

**Conclusion.** On bugs nobody tuned for, the LLM tester does not trigger more bugs than a checklist. Its
advantage on the 8-scenario sealed2 pilot (sec 0b/0c) did not hold. What does hold is the pipeline: the LLM
explores, and differential replay against a known-good build keeps 27% of its claims, about 74% of them correct,
without losing a single correctly named bug. That turns a noisy tester into a usable bug report. The precision
numbers rest on an LLM judge, which varies by about one claim between reruns (sec 0c). The oracle numbers do not.

## 0. Follow-up (v2): search-based policies on a fresh held-out set

After the negative DQN result, two non-learning policies were added (`bugscout/rl/policies.py`):
- `explore`: online state-graph exploration (GUI fuzzing) over the public observation. Untried
  (screen, action) edges come first, then untried action pairs/triples; edges that changed nothing
  are penalised.
- `hybrid`: one pass of the heuristic checklist, then `explore` for the rest of the budget.

**Protocol.** The policies were tuned on train/validation only, then frozen and committed
(`4ea4f80`, `configs/frozen_policies_v2.yaml`). The primary hypothesis was also fixed then:
*hybrid > heuristic*. Eight new templates (B21–B28) and the split `sealed2` (40 scenarios, seed 4242,
sha256 `c20424ae…f403`) were written by a separate agent in its own git worktree and merged
afterwards (`6e8ee1f`). The policy author had not seen them before the policies were frozen.

**Live result** (`20261124T070058Z_devbox-sealed2-live_d8ca5c`; real Chromium on 2 Devboxes;
240 episodes; 35.1 Devbox-minutes; 0 harness errors; 0 false positives; 0 unmapped):

| policy | defects / 100 actions | recall of injected bugs | multi-step bugs found |
|---|---|---|---|
| **hybrid** | **4.14** | 0.54 | 36/85 |
| heuristic | 3.79 | 0.50 | 31/85 |
| coverage | 3.71 | 0.49 | 30/85 |
| explore | 3.43 | 0.45 | 26/85 |
| random | 2.86 | 0.37 | 18/85 |
| dqn (s222) | 2.64 | 0.35 | 15/85 |

**Paired bootstrap, 95% CI:**
- **hybrid vs heuristic (primary): +0.36 [+0.07, +0.71]. Hybrid is better.** It won 5 scenarios,
  lost 0 and tied 35. The effect is real but small.
- explore vs random: +0.57 [0.00, +1.21], borderline. Explore vs coverage: −0.29 [−1.07, +0.50],
  inconclusive. Explore vs heuristic: −0.36 [−1.21, +0.43], inconclusive.
- DQN loses to hybrid, heuristic and coverage, and is inconclusive vs random. This confirms
  section 1 on a new set.

**Fast simulator, same split** (`artifacts/examples/fast_v2/v2-sealed2-fast.md`): hybrid 3.86 vs
heuristic 3.79, +0.07 [0.00, +0.21], inconclusive. The browser run separated them more because the
browser-only template rewarded the exploration phase.

**Per template (live).** B23 and B26 were found by every policy. B21 was found by none, and B24
by at most 1 in 13 episodes. So two of the eight new bugs are effectively out of reach for all
current policies. B28 shows the value of exploration most clearly: the checklist never found it
(0/17), random found it 11/17, coverage 14/17 and hybrid 4/17. The hybrid's explore phase gets only
about 12 actions, which is too few to reach B28 reliably.

**Conclusion.** Checklist + exploration is the best policy measured. It is significantly but only
modestly better than the checklist. Exploration alone is about as good as coverage-guided, not
better. The clearest headroom is budget allocation: a checklist that is shorter or interleaved with
exploration should recover much of B28 without losing what the checklist finds. That would need
a fresh sealed split to test, because `sealed2` is now used.

Other changes merged with sealed2: the new author's 2,000+-episode sweeps found oracle
attribution mistakes, including one in B10 (the wrong fingerprint was recorded when an undone task
was seen only at a later step). These were fixed. The v1 numbers in section 1 were produced before
that fix and are left as recorded.

## 0b. PPO and an LLM (computer-use style) tester

**PPO** (`configs/frozen_ppo_candidates.yaml`). Both variants come from sb3-contrib 2.4.0:
MaskablePPO receives the public validity mask, and RecurrentPPO adds a 64-unit LSTM memory.
Each used 150k steps and 3 seeds on CPU, with the same env and reward as DQN. With `ent_coef` 0.01
every seed collapsed onto 1–2 actions (validation ≤ 2.1 defects/100). With 0.05 the collapse was
gone (validation 3.6–4.0 for the best seeds). Held-out results in the fast simulator, best
validation seed each:

| defects / 100 actions | sealed2 (B21–B28) | sealed (B14–B20, used) |
|---|---|---|
| hybrid | 3.86 | 4.43 |
| heuristic | 3.79 | 4.57 |
| DQN | 2.57 | 2.43 |
| random | 2.14 | 1.93 |
| MaskablePPO | 2.00 | 3.36 |
| RecurrentPPO | 1.64 | 2.64 |

Neither variant came close to the checklist, so they were not run on Devboxes. Memory (LSTM)
did not help.

**LLM tester pilot** (`artifacts/examples/llm_pilot/`, `bugscout/llm_agent.py`,
`scripts/llm_pilot.py`):
- **Setup.** At each step Claude Sonnet, called through the local `claude -p` CLI on the
  subscription with no API key, sees a screenshot of real Chromium plus its own running notes, the
  values it typed and the exported CSV. It then picks one of the same 18 actions and gives a reason.
- **Scoring.** It used the same 35-action budget and was scored by the same oracle. The scenarios
  were the first 8 of sealed2 in manifest order. It ran locally, not on a Devbox. The prompt was
  written before the pilot and was not changed after the one-scenario smoke test. The pilot made
  280 model calls averaging 7.0 s, with 1 unparseable reply.

| policy (8 scenarios, browser) | defects / 100 actions | recall | mean actions to 1st bug |
|---|---|---|---|
| hybrid | 5.00 | 14/25 | 18.4 |
| heuristic | 4.64 | 13/25 | 17.9 |
| LLM tester | 4.64 | 13/25 | **9.6** |

The pilot is exploratory (n = 8). Every comparison is inconclusive: LLM vs hybrid −0.36,
95% CI [−2.50, +1.43].
- **Speed.** The LLM found its first bug about twice as fast as the other two.
- **Different bugs.** It was the only policy to catch B24 ("moving to DONE clears the assignee",
  2/4; heuristic and hybrid 0/4), which no policy had found in the 40-scenario live run. It missed
  B25, which the checklist always gets.
- **Reload overuse.** It spent 95 of 280 actions (34%) on reload + export.

**The LLM's own bug claims, compared with the oracle (read by hand from the final claims):**
- **Correct with a mechanism.** Several claims named real injected bugs and explained them:
  - CSV contains other projects' tasks (B26);
  - bulk update downgrades HIGH priority (B27);
  - a duplicate lands in a stale column (B22).
- **Recurring false alarms:**
  - "bulk update changed the wrong tasks". The prompt hid which task ids were selected, so this
    is a harness artefact.
  - "long titles are silently truncated". The typed title was 160 characters.
  - "badges should follow the filter". This is a contract disagreement, not a bug.

So an LLM judging bugs on its own has real insight but also a meaningful false-alarm rate. Pairing
it with an oracle that confirms by replay is what makes its findings trustworthy.

## 0c. Ideas from four papers, applied (2026-11-26)
All four runs are **exploratory**. Both held-out splits (`sealed`, `sealed2`) had already been used, and the LLM
comparison covers only 8 scenarios. Each idea was written into a plan file before its result existed. The plan file is
listed in the table, and the evidence is under `artifacts/examples/`.

| paper | idea applied | plan / evidence | outcome |
|---|---|---|---|
| WebRLED, arXiv 2504.19237 | curiosity reward (episodic × clipped global novelty) for PPO | `configs/curiosity_plan.yaml`, `examples/curiosity/` | **worse** (reward hacking) |
| DRIFT, NeurIPS'19 DRL wkshp | DRIFT-Sampler: softmax(Q / T) instead of greedy | `configs/sampler_plan.yaml`, `examples/drift_sampler/` | **no effect** |
| Wang et al., arXiv 2512.08944 | explicit abstention prompt + atomic-claim LLM judge | `configs/abstention_plan.yaml`, `examples/llm_pilot/` | **precision up; found a real uncatalogued bug** |
| PROSE, arXiv 2609.16660 | select checkpoints by the weakest bug family (min), not the mean | `configs/min_selection_plan.yaml`, `examples/min_selection/` | **mixed** |

The table values are verified unique defects per 100 actions, measured in the fast adapter.

**Curiosity (WebRLED).** On sealed2:
- plain PPO scored 2.00;
- curiosity + bug reward scored 0.86 (CI [−1.71, −0.64], worse);
- pure curiosity scored 0.86;
- random scored 2.14.

All six seeds were bad on sealed2, scoring between 0.00 and 1.29. On the old sealed split, curiosity + bug reward scored
2.64 against 3.36 for plain PPO, which is inconclusive.

The pure-curiosity policy uses only 5 of the 18 actions: OPEN_TASK 48% and SET_STATUS_NEXT 35%. Each status change moves
the column counts, which creates a "new" public state, so novelty can be farmed without testing anything. WebRLED
explores a URL/DOM state space that is far larger than our quantised 67-feature state, and in our state space this
loophole dominates.

**DRIFT-Sampler.** Temperatures were picked on validation: DQN T = 0.1 and PPO T = 1.

| split | DQN greedy → sampled | PPO greedy → sampled | heuristic / hybrid |
|---|---|---|---|
| sealed2 | 2.57 → 2.57 | 2.00 → 2.50 | 3.79 / 3.86 |
| sealed | 2.43 → 3.00 | 3.36 → 3.07 | 4.57 / 4.43 |

None of the sampled-vs-greedy differences is significant. The weakness of the learned policies is the value they learned,
not too little randomness.

**Abstention + claim judge (Wang et al.).** The tester's own `suspected_bug` claims were judged against ground truth by
`scripts/claim_judge.py`, with Sonnet as judge. The judge sees the injected bugs; the tester never does. Prompt v2 adds
only the explicit instruction "leave it empty unless the evidence shows it". Everything else is held constant, including
the hidden bulk-selection ids.

| | v1 | v2 |
|---|---|---|
| steps carrying a claim | 89% | 25% |
| distinct atomic claims / episode | 9.9 | 3.9 |
| claim precision, injected bugs only | 10% (8/79) | 23% (7/31) |
| claim precision, incl. confirmed bug U0 below | 19% (16/83) | **45%** (14/31) |
| injected bugs correctly named (of 25) | 8–9 | 5–6 |
| oracle defects/100 (what it actually triggered) | 4.64 | 4.29 (paired diff −0.36, CI [−1.79, 1.07]) |

Two notes on these numbers:
- The judge itself varies by about ±1 bug between repeated runs.
- As the paper warns, the precision gain comes partly from saying less: v2 names fewer injected bugs. What the tester
  actually triggers, as measured by the oracle, did not change significantly.

**U0: a real bug found only by the LLM.** It is not in the catalog. In the clean app, saving an edit to one task in its
dialog updates the card in place, but it refetches neither the column badges nor the activity panel. The cause is the
optimistic update in `app/frontend/src/App.tsx`, the `api.update` branch.

Confirmed in Chromium on clean instance `validation-002`. After moving a task from BACKLOG to IN_PROGRESS:
- the badges read BACKLOG 1 / IN_PROGRESS 4 while the columns held 0 / 5 cards;
- the activity panel stayed empty until reload.

The oracle never checks badge/card agreement after a single edit, so no rule-based policy could be credited for it.
Among the LLM's "false alarms", the most-repeated ones were this real bug. The other repeated ones are harness
artefacts:
- the CSV preview is cut to 14 lines, which produced "export omits task" claims;
- the bulk ids were hidden.

Repetition by itself was not evidence either way.

**Min-aggregated checkpoint selection (PROSE).**
- DQN: min and mean selection pick the same checkpoint, which is the frozen `dqn_s222`.
- PPO: min selection picks s333@95k instead of s111@130k. On B13 the two differ by 3 vs 2 found out of 15 episodes.

| split | ppo_min | ppo (mean pick) | verdict |
|---|---|---|---|
| sealed2 | 2.79 | 2.00 | CI [0.07, 1.50], better |
| sealed | 2.79 | 3.36 | inconclusive |

Not robust, and both picks still lose to heuristic.

**Bottom line.** None of the RL-side ideas closes the gap to the checklist or the hybrid. The useful outcomes are on the
LLM side:
- the explicit abstention instruction cuts the claim noise about 3×;
- the LLM tester found a real UI bug that is outside the catalog and invisible to every rule-based policy.

The next oracle/catalog revision should add a check for badge/card agreement after an edit.

## 1. Primary result: sealed split, real browser, 2 Namespace Devboxes (LIVE)

Run `20261124T040828Z_devbox-sealed-live_fe011a`:
- 2 ephemeral Linux Devboxes (size S, `builtin:default`), both COMPLETED and expired.
- 40 pre-registered scenarios × 4 policies = 160 paired real-browser episodes, plus 18.3 Devbox-minutes.
- 577 s wall clock; 98 ms mean action latency.
- Templates B14–B20 were never trained on or used for model selection.
- DQN = frozen `dqn_s222`, sha256 `275719c4…648d`.

| policy | verified defects / 100 actions | recall (detectable) | FP rate | unmapped verified | actions → 1st defect |
|---|---|---|---|---|---|
| heuristic | **6.71** | 0.85 (94/110) | 0 | 0 | 11.3 |
| coverage | 4.86 | 0.62 (68/110) | 0 | 1* | 9.8 |
| **dqn** | 4.07 | 0.52 (57/110) | 0 | 0 | 13.1 |
| random | 4.00 | 0.51 (56/110) | 0 | 0 | 10.4 |

Paired bootstrap over scenarios (2,000 resamples, 95% CI, Δ = DQN − baseline):
- vs heuristic: Δ −2.64 [−3.36, −1.93], **heuristic better** (W/L/T 0/25/15)
- vs coverage: Δ −0.79 [−1.50, −0.14], **coverage better**
- vs random: Δ +0.07 [−0.64, +0.79], **inconclusive**

Strata (recall):

| | shared family, unseen template (B17, B18, B20) | new family (B14, B15, B16, B19) |
|---|---|---|
| heuristic | 32/48 | 62/62 |
| dqn | 10/48 | 47/62 |
| coverage | 7/48 | 61/62 |
| random | 3/48 | 53/62 |

DQN's only per-template win is B17 (blank title on edit: 6/10 vs ≤2/10), which fits its learned
habit of repeated title edits. Its worst gaps are B20 (duplicate→delete, 3/23 vs 23/23) and B16
(Escape, 7/14).

\* **Known oracle error in this run.** One coverage episode (sealed-036) produced a verified but
mis-named fingerprint, `undo.restore-fidelity.exists`. A B20 collateral delete removed a task that
an *earlier* undo had restored. It was fixed after the run (commit 141907b) and pinned as an exact
regression test (`tests/integration/test_live_regressions.py`). The recorded run is left unchanged.
The defect itself (B20) was real, so the 0.00 FP rate is correct; the finding is just named wrong.

## 2. Fast simulator, same sealed split (all 3 training seeds)
`artifacts/runs/final-sealed-fast-dqn_s{111,222,333}`. B14/B16 are excluded from the denominator
(not modelled in the simulator).

| | s111 | s222 | s333 | heuristic | coverage | random |
|---|---|---|---|---|---|---|
| defects/100 | 1.00 | 2.43 | 2.64 | 4.57 | 2.36 | 1.93 |
| vs heuristic (CI) | −3.57 [−4.21,−2.93] | −2.14 [−2.86,−1.50] | −1.93 [−2.43,−1.43] | | | |
| vs random (CI) | −0.93 [−1.50,−0.43] | +0.50 [−0.07,+1.07] | +0.71 [+0.14,+1.36] | | | |

Across seeds, DQN ranges from worse-than-random to slightly-better-than-random, and always loses to
the heuristic. Seed variance is large.

## 3. Validation (B11–B13) and seen templates (B01–B10), fast simulator
- Validation (`final-validation-fast-dqn_s*`): DQN 3.14 / 4.48 / 4.10; heuristic 4.48, coverage 3.81,
  random 3.14. The DQN numbers are **optimistically biased**: each checkpoint was selected on this
  same validation set (30 checkpoints per seed, baselines get one shot).
- Seen templates (train split, 60 new scenarios, obs v1 policy): DQN 4.62 vs heuristic/coverage
  5.91 (CI excludes 0), vs random 4.14 (inconclusive). DQN found its first defect fastest
  (6.9 actions vs ~13.5).

## 4. Diagnosis: why RL did not win
1. **The heuristic is a strong prior.** The checklist covers every action family once in ~23 steps,
   which matches how these defects are seeded (most need ≤4 actions).
2. **Policy collapse into a loop.** After its opening, the greedy DQN repeats
   `OPEN_NEXT → EDIT_TASK_TITLE → RELOAD` (validation: EDIT 329, OPEN_NEXT 309 of 1,050 actions), so it
   never reaches multi-step workflows like duplicate→delete (B20) or the 5-step filter cycle (B05).
3. **Reward sparsity and transfer.** Unseen templates reward different actions (duplicate, export)
   than the training pool. DQN learns what paid off in training, not a general exploration strategy.
4. **Not reward hacking.** Top-reward training episodes are 97% bug reward (32 of ~33). Shaping
   contributes ≤1.4, and the no-shaping ablation reaches the same top episodes
   (best validation 2.95 vs 3.14 shaped, seed 111).

Plausible next steps (not done): a recurrent or action-history-richer policy, entropy and
diversity at evaluation, PPO, a training pool with more workflow diversity, or curriculum learning.
Each needs a **fresh** sealed partition, because this one is now spent.

## 5. Engineering outcomes (verified)
- 20 bug templates across 13 families and 3 severities. Each has a red/green witness: fast via
  `make reachability`; B14/B16 in Chromium via `tests/browser/test_reachability_browser.py`.
- 0 false positives: 120+150 clean random episodes, plus every clean control scenario in the
  sealed and validation runs.
- Parity, 100 sequences (2,500 steps): 0 state, observation or domain-fingerprint mismatches.
  The only differences are the documented browser-only fingerprints.
- CPU training: 150k steps in ~125 s, peak RSS 272 MB, `cuda_available: false`.
- Devbox hygiene: 4 Devboxes were created across Phase 0, the live evaluation and the demo; all
  were expired, and `devbox list` shows no `bugscout-*` boxes.
