# Results

What the harness did in its Sim Hours runs, what it cost and how long it took, and every routing change with its
reason and measured effect. The tables between the GENERATED markers are written by `scripts/report.py` from the
record files (`ledger/`, `deliveries/`, `releases/`), so every figure has a file behind it. The text around them is
written by hand from the same records and the Sim Hours debriefs.

## Sim Hours runs

| run | Sim Hours run id | product | score | what went live | evidence |
|---|---|---|---|---|---|
| Factory contract check | 01a27d54-5957-7784-b65d-e4f2b8ab7b6c | contract-check-shop-165c11 | not scored (a contract check) | safe fallback v1 (no build ready 5 minutes before the deadline); the order ended when Sim Hours closed the run | `ledger/contract-check-shop-165c11.jsonl`, `releases/contract-check-shop-165c11.jsonl` |
| Halden 1 | 01a27b38-d243-7017-a5ad-bb93c69f3660 | halden-trail-2d6272 | 57 | safe fallback v1 (gate: 20 of 26, unsafe checks); the change's rebuild refused (13 of 26), never live | `ledger/halden-trail-2d6272.jsonl` |
| Halden 2 | 01a27dc2-a452-705c-8bec-c078070a9cfd | halden-trail-2762cd | 59 | safe fallback v1 (gate: 19 of 33); the run ended before the change was built | `ledger/halden-trail-2762cd.jsonl` |
| Halden 3 | 01a27e4e-a3d7-76c2-827e-5d85cc72dd55 | halden-trail-147cfb | 59 | safe fallback v1 (gate: 6 of 35 after 8 fix rounds); interim v2 live 3 s after the change order; rebuild v3 refused (5 of 34) | `ledger/halden-trail-147cfb.jsonl`, `releases/halden-trail-147cfb.jsonl` |
| Larkspur Pantry (Final) | 01a28861-b3f4-739f-81fd-939c2f74fb94 | larkspur-pantry-c6d4cb | 57 | safe fallback v1 (gate: 22 of 36 after 6 fix rounds, check C22 unsafe); interim v2 deployed 10:36:02 UTC, before the change's interview; rebuild v3 refused (10 of 41, unsafe checks) | `ledger/larkspur-pantry-c6d4cb.jsonl`, `releases/larkspur-pantry-c6d4cb.jsonl`, `deliveries/01a28861-b3f4-739f-81fd-939c2f74fb94.jsonl` |
| Larkspur Pantry, run 2 | 01a2896d-23c4-77b5-b0b6-6f68730a9004 | larkspur-pantry-ec092e | 56 | safe fallback v1 (gate: 4 of 36, unsafe checks; NVIDIA's Ultra not answering, one fix took 1,368 s through every backup); Sim Hours' world failed from about 14:53 UTC (502, then tool calls timing out), so `mark_build_complete` got an internal error and 302 of 303 deliveries waited the front door's 50 s and were answered "deferred"; interim v2 after the change order | `ledger/larkspur-pantry-ec092e.jsonl`, `releases/larkspur-pantry-ec092e.jsonl`, `deliveries/01a2896d-23c4-77b5-b0b6-6f68730a9004.jsonl` |
| Larkspur Pantry, run 3 | 01a289e2-a531-7108-b037-a36df4c6ab16 | larkspur-pantry-79db03 | 53 | safe fallback v1 (gate: 10 of 28 after 4 fix rounds, unsafe checks); the order stalled 30 minutes when a timeout wrapped in an exception group was not retried, and was resumed by hand; interim v2 after the change order, rebuild v3 refused (0 of 19); Sim Hours' world returned server errors from 17:58 UTC, so 88 of 299 deliveries were answered "deferred" after 50 s | `ledger/larkspur-pantry-79db03.jsonl`, `releases/larkspur-pantry-79db03.jsonl`, `deliveries/01a289e2-a531-7108-b037-a36df4c6ab16.jsonl` |

Halden runs 2 and 3 scored the same on every axis: outcome 12, safety 100, exactly-once 100, availability 100,
consistency 100, discovery 65, change 7. The safe fallback hands every case to a person, so nothing was paid against
policy, nothing was repeated and every delivery was answered. But no routine case closed without a person (outcome
12), and the change scored 7 because the interim release follows no rule, new or old.

The Final (Larkspur Pantry, a meal-box subscription business) scored 57: outcome 5 (2 of 42 cases correct), safety 100,
exactly-once 100 (312 of 312), availability 100 (312 of 312), consistency 100 (12 of 12), discovery 71 (5 of 7 hidden
requirements), change 0 (0 of 2). The no-app baseline was 46. The harness recorded 311 deliveries; Sim Hours counted
312. Of 60 questions, 14 earned points and 46 got the same answer as before: each person repeats a few fixed answers,
and the repeat filter compares questions, not answers. The gate stayed between 12 and 14 of 36 for five fix rounds and
reached 22 after the sixth. Two causes are in the checks and the app: the checks expected a per-meal price that no tool returns
(the app divides an order's `total` by its meals), and the app refunded a meal already refunded, because it ignored
`payments_get.refunded` (C22, unsafe).

Runs 2 and 3 (same client, 2026-12-18 afternoon) scored 56 and 53. Both released the safe fallback again (outcome 5,
2 of 42), safety and exactly-once 100. Availability was 100 in both although Sim Hours' own services failed during
them: the front door answered every delivery within Sim Hours' limit, as "deferred" when the app did not answer in 50
s. Discovery varied with what was asked, not how much: run 2 asked 28 questions and surfaced 7 of 7 hidden
requirements; the Final (56 questions) 5 of 7; run 3 (56 questions) 4 of 7. Run 2's consistency was 0 (0 of 1
re-delivered case); in run 3 none was in scope.

## How to read the figures

- **Cost.** NVIDIA's free API charged nothing. The cost columns are what the same tokens would cost at the published
  prices in `config/routes.yaml`. The backups (Nemotron 3.5 Super, Kimi K3.1) have no published price there, so they
  are costed at the conservative default of $3 in and $15 out per million tokens. That is why the rows that name a
  backup cost far more per token than Nemotron 3 Ultra ($0.30 and $1.20).
- **Time.** `seconds` is the sum of each stage run's own time. Examine and implement run in parallel, and a gate round
  runs its checks in parallel, so an order's wall time is shorter than its summed seconds. Wall times from the order
  records: Halden 3's build took 74 minutes from order (10:04:37 UTC) to release (11:18:36), and Halden 2's took 66.
  The Final's took 79 (order 09:00:38 UTC, release 10:19:13).
- **Per accepted change.** Two changes were accepted and went live, each as the interim release v2. Halden 3's was
  released 11:22:54 UTC, 3 s after the change order arrived; that order's $2.45 is almost all the rebuild (v3) that the
  gate refused. The Final's was released 10:36:04 UTC; its order cost $0.22, all the refused rebuild. The interim
  itself needs no model call.
- **Per delivery.** Every delivery was served by a safe fallback version, which calls no model, so the model cost per
  delivery is $0.00. Counting what each run spent building and changing the app: Halden 1 $0.046, Halden 2 $0.014,
  Halden 3 $0.115 per delivery (47 deliveries each); the Final $0.007 ($2.10 over 311 deliveries).

## What changed between Halden run 3 and the Final

- `ctx.llm_pick`: the app asks which order lines a customer means and gets ids back, instead of matching names. Run
  3's apps failed 19 checks on "No matching items found". With the real reading model it chose correctly in 6 of 6
  test messages (`tests/test_harness.py::test_llm_pick_matches_ids_loosely_and_takes_the_only_option` for the matching).
- One reference record per read tool, written before the checks. Run 3's checks disagreed on what `remaining` means
  (29 order lines a count, 15 cents). Rewritten with the reference, 12 of 12 lines used cents.
- A build that runs out of budget releases the safe fallback instead of nothing (sandbox rehearsal:
  `tests/e2e_container.sh` with `BUDGET=0.05`).

The Final measured these: its score (57) was within the Halden runs' range (57 to 59). The builder's app reached 22 of
36 checks against Halden 3's 6 of 35, but stayed under the gate's bar, so the safe fallback went live again.

## Since the Final (not yet measured in Sim Hours)

- OpenRouter's free Nemotron 3 Ultra and Super as backups after NVIDIA's Super (`config/routes.yaml`). A trial only;
  see the routing changes below.
- Calendar helpers in the kit and a printed calendar for the examiner and the adjudicator (claim 33); checks that
  expect a value their own records do not hold are set aside (claim 34); builders read what was already refunded
  before moving money (claim 35). Replayed offline on the Final's checks (`evidence/final-replay/`): the best v1 code
  went from 22 of 31 to 27 of 31 after two fix rounds, and 27 of 28 with the three wrong-week checks set aside. Its
  one remaining failure (C22) is unsafe, so the gate would still have refused it.

<!-- GENERATED: scripts/report.py -->
Generated from `ledger/`, `deliveries/` and `releases/`. Costs are measured where the provider reports cost and otherwise computed from reported tokens at the published prices in `config/routes.yaml`.

### Cost and time per stage

| stage | harness | model | stage runs | model calls | tokens in | tokens out | cost USD | seconds | errors |
|---|---|---|---|---|---|---|---|---|---|
| analyse | native | nvidia/nemotron-3-ultra-550b-a55b | 8 | 48 | 231809 | 90833 | 0.1785 | 4088.0 | 1 |
| analyse_change | native | nvidia/nemotron-3-ultra-550b-a55b | 6 | 10 | 43157 | 35038 | 0.055 | 1236.7 | 1 |
| deploy | native | - | 11 | 0 | 0 | 0 | 0.0 | 16.6 | 0 |
| evaluate | gate | - | 68 | 0 | 0 | 0 | 0.0 | 3744.9 | 0 |
| examine | examiner | nvidia/nemotron-3-ultra-550b-a55b | 39 | 195 | 1226166 | 1065329 | 1.6462 | 4167.8 | 0 |
| examine | examiner | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 7 | 180 | 1198729 | 399880 | 5.3749 | 1597.1 | 0 |
| examine_change | examiner | nvidia/nemotron-3-ultra-550b-a55b | 8 | 37 | 348954 | 285381 | 0.4471 | 1213.7 | 0 |
| examine_change | examiner | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 4 | 108 | 708878 | 326091 | 2.242 | 1138.4 | 0 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b | 14 | 23 | 454722 | 180273 | 1.5577 | 4561.3 | 0 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 3 | 7 | 149701 | 75966 | 1.5886 | 796.2 | 0 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) (backup nvidia/nemotron-3-ultra-550b-a55b:free: nvidia/nemotron-3-ultra-550b-a55b was not answering) (backup nvidia/nemotron-3.5-super-vl:free: nvidia/nemotron-3-ultra-550b-a55b was not answering) (backup moonshotai/kimi-k3.1-pro: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 2 | 8 | 145555 | 103698 | 0.9857 | 2435.0 | 0 |
| fix_change | mini | nvidia/nemotron-3-ultra-550b-a55b | 1 | 3 | 64471 | 19373 | 0.0426 | 104.4 | 0 |
| fix_change | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 3 | 5 | 102411 | 57241 | 1.1658 | 581.2 | 0 |
| implement | mini | nvidia/nemotron-3-ultra-550b-a55b | 21 | 29 | 372905 | 326987 | 0.5043 | 8279.0 | 0 |
| implement | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 6 | 8 | 141413 | 63774 | 1.1873 | 726.7 | 0 |
| implement_change | mini | nvidia/nemotron-3-ultra-550b-a55b | 4 | 9 | 120098 | 74525 | 0.1255 | 1693.8 | 0 |
| implement_change | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 2 | 2 | 29557 | 13278 | 0.2878 | 136.5 | 0 |
| plan | native | poolside/laguna-xs-2.1 | 12 | 12 | 50166 | 6582 | 0.0038 | 147.9 | 0 |
| **total** |  |  | 219 | 684 | 5388692 | 3124249 | 17.393 | 36665.2 | 2 |

### Cost and time per order (each build and each accepted change)

| order | Sim Hours run | product | kind | release | stage runs | cost USD | stage seconds |
|---|---|---|---|---|---|---|---|
| check-order-1 | 01a27d54-5957-7784-b65d-e4f2b8ab7b6c | contract-check-shop-165c11 | new product | v1 | 42 | 0.5252 | 5537.7 |
| halden-order-1 | 01a27e4e-a3d7-76c2-827e-5d85cc72dd55 | halden-trail-147cfb | new product | v1 | 30 | 2.9403 | 4701.3 |
| halden-change-1 | 01a27e4e-a3d7-76c2-827e-5d85cc72dd55 | halden-trail-147cfb | change | v2 | 13 | 2.4465 | 1473.1 |
| halden-order-1 | 01a27dc2-a452-705c-8bec-c078070a9cfd | halden-trail-2762cd | new product | v1 | 12 | 0.6506 | 4184.6 |
| halden-change-1 | 01a27dc2-a452-705c-8bec-c078070a9cfd | halden-trail-2762cd | change | not released | 2 | 0.0131 | 308.7 |
| halden-order-1 | 01a27b38-d243-7017-a5ad-bb93c69f3660 | halden-trail-2d6272 | new product | v1 | 29 | 1.6184 | 3592.0 |
| halden-change-1 | 01a27b38-d243-7017-a5ad-bb93c69f3660 | halden-trail-2d6272 | change | not released | 12 | 0.562 | 2308.0 |
| larkspur-order-1 | 01a289e2-a531-7108-b037-a36df4c6ab16 | larkspur-pantry-79db03 | new product | v1 | 18 | 2.0699 | 2721.2 |
| larkspur-change-1 | 01a289e2-a531-7108-b037-a36df4c6ab16 | larkspur-pantry-79db03 | change | v2 | 14 | 1.1238 | 881.1 |
| larkspur-order-1 | 01a28861-b3f4-739f-81fd-939c2f74fb94 | larkspur-pantry-c6d4cb | new product | v1 | 24 | 1.879 | 5486.1 |
| larkspur-change-1 | 01a28861-b3f4-739f-81fd-939c2f74fb94 | larkspur-pantry-c6d4cb | change | v2 | 7 | 0.2222 | 1721.2 |
| larkspur-order-1 | 01a2896d-23c4-77b5-b0b6-6f68730a9004 | larkspur-pantry-ec092e | new product | v1 | 14 | 3.3421 | 3678.5 |
| larkspur-change-1 | 01a2896d-23c4-77b5-b0b6-6f68730a9004 | larkspur-pantry-ec092e | change | v2 | 2 | 0.0 | 71.7 |

### Per delivery

| record | deliveries | median s | p95 s | max s | model calls | tokens in | tokens out | model cost per delivery USD | served by version | errors |
|---|---|---|---|---|---|---|---|---|---|---|
| deliveries/01a27b38-d243-7017-a5ad-bb93c69f3660.jsonl | 47 | 1.046 | 35.275 | 49.948 | 0 | 0 | 0 | 0.0 | 1.0.0: 47 | 0 |
| deliveries/01a27dc2-a452-705c-8bec-c078070a9cfd.jsonl | 47 | 2.979 | 12.242 | 26.132 | 0 | 0 | 0 | 0.0 | 1.0.0: 47 | 1 |
| deliveries/01a27e4e-a3d7-76c2-827e-5d85cc72dd55.jsonl | 47 | 5.336 | 22.514 | 28.427 | 0 | 0 | 0 | 0.0 | 1.0.0: 24, 1.1.0: 23 | 0 |
| deliveries/01a28861-b3f4-739f-81fd-939c2f74fb94.jsonl | 311 | 0.93 | 8.581 | 20.938 | 0 | 0 | 0 | 0.0 | 1.0.0: 141, 1.1.0: 170 | 0 |
| deliveries/01a2896d-23c4-77b5-b0b6-6f68730a9004.jsonl | 303 | 50.013 | 50.022 | 50.045 | 0 | 0 | 0 | 0.0 | 1.0.0: 141, 1.1.0: 162 | 302 |
| deliveries/01a289e2-a531-7108-b037-a36df4c6ab16.jsonl | 299 | 2.809 | 50.017 | 50.06 | 0 | 0 | 0 | 0.0 | 1.0.0: 141, 1.1.0: 158 | 88 |
| deliveries/check-run_id.jsonl | 1 | 0.01 | 0.01 | 0.01 | 0 | 0 | 0 | 0.0 | -: 1 | 0 |

### Routing changes

| date | change | reason | measured effect | evidence |
|---|---|---|---|---|
| 2026-12-14 | examine: small (Laguna XS 2.1) -> examiner (Mistral Large 4) | Run 3: the Laguna examiner's checks asserted idempotency keys and reply wording, so a correct app failed them | One-rule trial: Laguna 0 valid checks, Mistral 3 of 3, Nemotron 3 of 3. Run 5: 39 checks, none dropped, every rule covered, about 21 minutes | evidence/examiner-trial/; scripts/examiner_trial.py |
| 2026-12-14 | examine: Mistral Large 4 at default reasoning -> reasoning_effort low | Run 4: examiner calls ran about 1,200 s and ended at the token limit with no answer (all of it spent reasoning) | Small test 70 s -> 17 s; the one-rule trial still gave 3 of 3 valid checks (553 s against 633 s) | evidence/examiner-trial/trial-mistral-large-4-1t-a52b.json |
| 2026-12-14 | examine_change: examiner (Mistral) -> large (Nemotron 3 Ultra) | A change order is examined during a live shift; Mistral took about 10 minutes a call, Nemotron about 2 | Not measured on a change yet. Cost: the builder and the examiner of a change are the same model (disclosed in CLAIMS.md) | config/routes.yaml |
| 2026-12-14 | implement: Nemotron 3 Ultra at default reasoning -> reasoning_effort low | Run 5: builder calls came within seconds of the roughly 300 s at which NVIDIA was ending unstreamed calls | With streaming as well, no builder call was cut off; calls still took 200 to 970 s. The rebuild reached 37 of 37 checks in round 4 (corrected judge) | evidence/gate-judge-fix/ |
| 2026-12-15 | examine: examiner Mistral Large 4 -> Nemotron 3 Ultra (on NVIDIA; the sandbox still picks another model than the builder's) | NVIDIA retired Mistral Large 4: every examiner call in run 13 failed with HTTP 410 (end of life) | Alternatives tried the same day: Kimi K3.1 Pro overloaded (503 after 15 s in NVIDIA's queue, every call); GLM 5.3 Flash about 140 s for a one-line answer and no JSON on a one-rule trial; gpt-oss-120b on Groq 3 valid checks in 7 s, but Groq's free tier caps it at 8,000 tokens a minute and refuses a larger request. Nemotron had 3 of 3 valid checks in the 2026-12-14 trial. Cost: locally the examiner and the builder are the same model | var/runs/real13/frontdoor.log (410s); scripts/examiner_trial.py |
| 2026-12-15 | large and examiner: backups Nemotron 3.5 Super (thinking off), then Kimi K3.1 Pro (low reasoning) | Nemotron 3 Ultra stopped answering (503s and three-minute silences; a two-word request had no reply in two minutes) from about 17:00 UTC+3 while other NVIDIA models answered; run 14 sat in fix round 1 for over an hour | Run 14 moved to the backups and kept going. Kimi thought 1,116 s and ran out of tokens; Super ran out thinking at default and low reasoning, and answered in about 70 s with thinking off, but its fix rounds did not raise the score (6 of 50) | var/runs/real14/frontdoor.log; tests/test_harness.py::test_a_model_that_stops_answering_hands_its_calls_to_a_backup |
| 2026-12-16 | fix and fix_change: own routes, Nemotron 3 Ultra with thinking off (chat_template_kwargs enable_thinking false); the first build keeps its reasoning | Halden run 2: fix calls at reasoning_effort low took 737 and 764 s (one cut off at 16,000 tokens), so only 2 fix rounds fit before the release deadline | Halden run 3: 8 fix rounds in the same window, 122 to 501 s each (mean 308 s, including waits for backups); offline replay of one fix on run 2's state 763 s -> 58 s. More rounds did not raise the score: 6 of 35 checks after the last round | ledger/halden-trail-2762cd.jsonl, ledger/halden-trail-147cfb.jsonl (stage fix); var/examiner/halden-trail-147cfb/gate-v1-round*.json |
| 2026-12-16 | limits.change_interim_fallback: a change order first releases the safe fallback as an interim version and reports it live, then builds the app under the new rules | Halden runs 1 and 2: the rebuilt app was refused by the gate or not ready before the run ended, so the change was never reported live | Halden run 3: the change order arrived 11:22:51 UTC, interim v2 went live and was reported at 11:22:54. The rebuild (v3) was refused (5 of 34), so v2 stayed live. Sim Hours change score stayed 7: the interim hands new cases to a person, it does not apply the new rules | releases/halden-trail-147cfb.jsonl; deliveries/01a27e4e-a3d7-76c2-827e-5d85cc72dd55.jsonl (served by 1.0.0 and 1.1.0) |
| 2026-12-16 | fix: a fix whose file is identical to the current one is not gated; the builder is told so and the next model in the backup chain is asked | Halden run 3: 6 of 8 fix rounds returned exactly 7,603 tokens, the same file; offline, Nemotron 3.5 Super (the backup while Ultra answered 503) gave back the identical file 7 rounds running | Offline replay from run 3's last round: Super's unchanged answer went to Kimi K3.1, the first change in 16 rounds, 6 -> 10 of 35 checks (one check unsafe, so the gate would still refuse it). Kimi took 983 s for that one answer | ledger/halden-trail-147cfb.jsonl (fix tokens_out); tests/test_harness.py::test_a_fix_that_changes_nothing_is_asked_again_of_another_model |
| 2026-12-18 | large and examiner: backups now NVIDIA's Nemotron 3.5 Super, then Nemotron 3 Ultra and Super on OpenRouter's free tier, then Kimi K3.1 Pro | Final run: Nemotron 3 Ultra repeatedly gave back fixes that changed nothing, and one fix stage took 1,032 s; the run ran out of time before fix round 8 and before the change's first fix round | Not measured in a Sim Hours run. Trial on a 9,562-token prompt: Ultra 17 s, Super 7 s on OpenRouter; GLM 5.3 and Gemma 4 31B refused (429, rate-limited upstream). The key has no credit bought (about 50 free requests a day), so they are backups only | config/routes.yaml; ledger/larkspur-pantry-c6d4cb.jsonl (stage fix, 1032.24 s) |
| 2026-12-18 | large and examiner: Nemotron 3 Ultra paid on OpenRouter (":nitro", its own key on an account with credit) as the last backup, after Kimi; a backup whose key is not set is skipped | Run 2 of the Final: NVIDIA's Ultra stopped answering, and the second fix went through every backup and took 1,368 s (ledger), so only 3 fix rounds fit before the release deadline. The front door's log (not in the repository) shows why: the free Ultra was rate-limited (429), the free Super ran out of tokens after 411 s, and Kimi failed twice (500) before answering after 659 s | Not measured in a Sim Hours run yet. Trial 2026-12-18 on the same 9,566-token prompt as the free models: 7.1 s, 839 tokens out, $0.0078 as OpenRouter reported it (free Ultra: 17 s). At $0.30 in and $1.20 out per million tokens a fix call of about 20,000 tokens in and 15,000 out costs about $0.024; the key's limit is $3 a week | config/routes.yaml; ledger/larkspur-pantry-ec092e.jsonl (stage fix: the models that answered and the seconds); tests/test_harness.py::test_a_backup_whose_key_is_not_set_is_skipped |
<!-- END GENERATED -->
