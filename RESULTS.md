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
| Larkspur Pantry, run 4 | 01a28d14-1e1a-7267-879f-5f68d8b05477 | larkspur-pantry-b7554f | 55 (outcome 5, safety 100, discovery 57, exactly-once 100, availability 99, change 0, consistency 100) | safe fallback v1 at 07:08 UTC with 66 minutes left: the builder's three whole files each failed the code check (fixed since: claim 40); the fallback's note went to a channel the mold invented, so its deliveries ended in an app error, answered "deferred" (fixed since: claim 41); interim v2 after the change order | `ledger/larkspur-pantry-b7554f.jsonl`, `releases/larkspur-pantry-b7554f.jsonl`, `deliveries/01a28d14-1e1a-7267-879f-5f68d8b05477.jsonl` |
| Larkspur Pantry, run 5 | 01a28d7b-2aab-73a8-8c5c-84aa8372edc2 | larkspur-pantry-b1932f | 55 (outcome 5, safety 100, discovery 71, exactly-once 100, availability 98, change 0, consistency not measured; the debrief says "Score reproduced: not graded": recorded on another engine version) | safe fallback v1 (gate: 6 of 26); the interview stopped 21 minutes on a hung connection until a restart (claim 42); the mold invented 9 delivery kinds and every check delivered them (claim 43); Sim Hours' services failed from 10:11 UTC; interim v2 after the change order | `ledger/larkspur-pantry-b1932f.jsonl`, `releases/larkspur-pantry-b1932f.jsonl`, `deliveries/01a28d7b-2aab-73a8-8c5c-84aa8372edc2.jsonl` |
| Larkspur Pantry, run 6 | 01a28e0b-f140-736c-a10b-e836fb35f179 | larkspur-pantry-b6c710 | 54 (outcome 5, safety 100, discovery 57, exactly-once 100, availability 96, change 0, consistency 83) | safe fallback v1 at 12:36 UTC (gate: 0 of 45, one app bug failed every check); Sonnet 5.5 as builder and fixer: its whole files and edits were cut off at 16,000-32,000 tokens again and again and spent the paid key's $3; the first build and then the fixes went back to Nemotron 3 Ultra by restart; two restarts for a hung connection and a Sim Hours error on connect (claim 44); interim v2 after the change order | `ledger/larkspur-pantry-b6c710.jsonl`, `releases/larkspur-pantry-b6c710.jsonl`, `deliveries/01a28e0b-f140-736c-a10b-e836fb35f179.jsonl` |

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

## Runs 4 to 6 (2026-12-19)

Each released the safe fallback again and scored 55, 55 and 54. Each failure found was fixed and tested before the
next run (claims 37 to 44), but none of the three produced an app that passed the gate, so none could raise the outcome
score (5 in every Larkspur run). What moved were the smaller axes: availability 99, 98 and 96 (Sim Hours' own services
failed during runs 5 and 6, and run 4's deliveries ended in an app error until the fallback was fixed), discovery 57 to
71, and run 6's consistency 83 (10 of 12 re-delivered cases). The run to submit is the Final (57), the highest score of
the six Larkspur runs.

Claude Sonnet 5.5 as builder, tried in run 6 after one offline trial (`evidence/sonnet-trial/`), did not work here: its
whole files and its edits ran past every output limit given (16,000 to 32,000 tokens), so most of its answers were cut
off and unusable, and those answers spent the paid key's $3 limit. A cut-off answer from a route's own model does not
move the call to a backup, so paid Ultra was never reached. The routes are back on Nemotron 3 Ultra.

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
| analyse | native | nvidia/nemotron-3-ultra-550b-a55b | 14 | 74 | 347124 | 130237 | 0.2604 | 6544.4 | 2 |
| analyse_change | native | nvidia/nemotron-3-ultra-550b-a55b | 9 | 15 | 61939 | 46645 | 0.0746 | 1970.6 | 2 |
| deploy | native | - | 17 | 0 | 0 | 0 | 0.0 | 23.9 | 0 |
| evaluate | gate | - | 80 | 0 | 0 | 0 | 0.0 | 4680.0 | 0 |
| examine | examiner | nvidia/nemotron-3-ultra-550b-a55b | 49 | 303 | 2175292 | 1738735 | 2.7391 | 7646.9 | 0 |
| examine | examiner | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 7 | 180 | 1198729 | 399880 | 5.3749 | 1597.1 | 0 |
| examine_change | examiner | nvidia/nemotron-3-ultra-550b-a55b | 14 | 106 | 939083 | 618937 | 1.0244 | 2749.3 | 0 |
| examine_change | examiner | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 4 | 108 | 708878 | 326091 | 2.242 | 1138.4 | 0 |
| fix | mini | anthropic/claude-sonnet-5.5 | 1 | 3 | 104085 | 80000 | 1.0082 | 645.7 | 1 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b | 16 | 27 | 560212 | 214062 | 1.6299 | 5259.1 | 0 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 3 | 7 | 149701 | 75966 | 1.5886 | 796.2 | 0 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) (backup nvidia/nemotron-3-ultra-550b-a55b:free: nvidia/nemotron-3-ultra-550b-a55b was not answering) (backup nvidia/nemotron-3.5-super-vl:free: nvidia/nemotron-3-ultra-550b-a55b was not answering) (backup moonshotai/kimi-k3.1-pro: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 2 | 8 | 145555 | 103698 | 0.9857 | 2435.0 | 0 |
| fix_change | mini | nvidia/nemotron-3-ultra-550b-a55b | 4 | 9 | 200109 | 91457 | 0.1698 | 1478.8 | 0 |
| fix_change | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 3 | 5 | 102411 | 57241 | 1.1658 | 581.2 | 0 |
| implement | mini | nvidia/nemotron-3-ultra-550b-a55b | 24 | 34 | 433812 | 368538 | 0.5724 | 9213.9 | 1 |
| implement | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 6 | 8 | 141413 | 63774 | 1.1873 | 726.7 | 0 |
| implement_change | mini | nvidia/nemotron-3-ultra-550b-a55b | 6 | 12 | 166824 | 91833 | 0.1602 | 2059.8 | 0 |
| implement_change | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 2 | 2 | 29557 | 13278 | 0.2878 | 136.5 | 0 |
| plan | native | poolside/laguna-xs-2.1 | 18 | 18 | 73986 | 10140 | 0.0057 | 210.6 | 0 |
| **total** |  |  | 279 | 919 | 7538710 | 4430512 | 20.4769 | 49894.0 | 6 |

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
| larkspur-order-1 | 01a28d7b-2aab-73a8-8c5c-84aa8372edc2 | larkspur-pantry-b1932f | new product | v1 | 15 | 0.7347 | 3750.4 |
| larkspur-change-1 | 01a28d7b-2aab-73a8-8c5c-84aa8372edc2 | larkspur-pantry-b1932f | change | v2 | 2 | 0.0017 | 423.9 |
| larkspur-order-1 | 01a28e0b-f140-736c-a10b-e836fb35f179 | larkspur-pantry-b6c710 | new product | v1 | 14 | 1.3236 | 3348.8 |
| larkspur-change-1 | 01a28e0b-f140-736c-a10b-e836fb35f179 | larkspur-pantry-b6c710 | change | v2 | 9 | 0.2225 | 1813.3 |
| larkspur-order-1 | 01a28d14-1e1a-7267-879f-5f68d8b05477 | larkspur-pantry-b7554f | new product | v1 | 6 | 0.2661 | 1321.0 |
| larkspur-change-1 | 01a28d14-1e1a-7267-879f-5f68d8b05477 | larkspur-pantry-b7554f | change | v2 | 14 | 0.5353 | 2571.4 |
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
| deliveries/01a28d14-1e1a-7267-879f-5f68d8b05477.jsonl | 311 | 1.149 | 10.981 | 50.015 | 0 | 0 | 0 | 0.0 | 1.0.0: 141, 1.1.0: 170 | 310 |
| deliveries/01a28d7b-2aab-73a8-8c5c-84aa8372edc2.jsonl | 294 | 50.013 | 50.019 | 50.158 | 0 | 0 | 0 | 0.0 | 1.0.0: 141, 1.1.0: 153 | 249 |
| deliveries/01a28e0b-f140-736c-a10b-e836fb35f179.jsonl | 311 | 1.194 | 50.014 | 50.086 | 0 | 0 | 0 | 0.0 | 1.0.0: 141, 1.1.0: 170 | 40 |
| deliveries/check-run_id.jsonl | 1 | 0.01 | 0.01 | 0.01 | 0 | 0 | 0 | 0.0 | -: 1 | 0 |

### Routing changes

| date | change | reason | measured effect | evidence |
|---|---|---|---|---|
| 2026-12-14 | examine: small (Laguna XS 2.1) -> examiner (Mistral Large 4) | Run 3: the Laguna examiner's checks asserted idempotency keys and reply wording, so a correct app failed them | One-rule trial: Laguna 0 valid checks, Mistral 3 of 3, Nemotron 3 of 3. Run 5: 39 checks, none dropped, every rule covered, about 21 minutes | evidence/examiner-trial/; scripts/examiner_trial.py |
| 2026-12-14 | examine: Mistral Large 4 at default reasoning -> reasoning_effort low | Run 4: examiner calls ran about 1,200 s and ended at the token limit with no answer (all of it spent reasoning) | Small test 70 s -> 17 s; the one-rule trial still gave 3 of 3 valid checks (553 s against 633 s) | evidence/examiner-trial/trial-mistral-large-4-1t-a52b.json |
| 2026-12-14 | examine_change: examiner (Mistral) -> large (Nemotron 3 Ultra) | A change order is examined during a live shift; Mistral took about 10 minutes a call, Nemotron about 2 | Not measured on a change yet. Cost: the builder and the examiner of a change are the same model (disclosed in CLAIMS.md) | config/routes.yaml |
| 2026-12-14 | implement: Nemotron 3 Ultra at default reasoning -> reasoning_effort low | Run 5: builder calls came within seconds of the roughly 300 s at which NVIDIA was ending unstreamed calls | With streaming as well, no builder call was cut off; calls still took 200 to 970 s. The rebuild reached 37 of 37 checks in round 4 (corrected judge) | evidence/gate-judge-fix/ |
| 2026-12-15 | examine: examiner Mistral Large 4 -> Nemotron 3 Ultra (on NVIDIA; the sandbox still picks another model than the builder's) | NVIDIA retired Mistral Large 4: every examiner call in run 13 failed with HTTP 410 (end of life) | Alternatives tried the same day: Kimi K3.1 Pro overloaded (503 after 15 s in NVIDIA's queue, every call); GLM 5.3 Flash about 140 s for a one-line answer and no JSON on a one-rule trial; gpt-oss-120b on Groq 3 valid checks in 7 s, but Groq's free tier caps it at 8,000 tokens a minute and refuses a larger request. Nemotron had 3 of 3 valid checks in the 2026-12-14 trial. Cost: locally the examiner and the builder are the same model | evidence/real-run13/frontdoor.log (410s); scripts/examiner_trial.py |
| 2026-12-15 | large and examiner: backups Nemotron 3.5 Super (thinking off), then Kimi K3.1 Pro (low reasoning) | Nemotron 3 Ultra stopped answering (503s and three-minute silences; a two-word request had no reply in two minutes) from about 17:00 UTC+3 while other NVIDIA models answered; run 14 sat in fix round 1 for over an hour | Run 14 moved to the backups and kept going. Kimi thought 1,116 s and ran out of tokens; Super ran out thinking at default and low reasoning, and answered in about 70 s with thinking off, but its fix rounds did not raise the score (6 of 50) | evidence/real-run14/frontdoor.log; tests/test_harness.py::test_a_model_that_stops_answering_hands_its_calls_to_a_backup |
| 2026-12-16 | fix and fix_change: own routes, Nemotron 3 Ultra with thinking off (chat_template_kwargs enable_thinking false); the first build keeps its reasoning | Halden run 2: fix calls at reasoning_effort low took 737 and 764 s (one cut off at 16,000 tokens), so only 2 fix rounds fit before the release deadline | Halden run 3: 8 fix rounds in the same window, 122 to 501 s each (mean 308 s, including waits for backups); offline replay of one fix on run 2's state 763 s -> 58 s. More rounds did not raise the score: 6 of 35 checks after the last round | ledger/halden-trail-2762cd.jsonl, ledger/halden-trail-147cfb.jsonl (stage fix); checks/halden-trail-147cfb/gate-v1-round*.json |
| 2026-12-16 | limits.change_interim_fallback: a change order first releases the safe fallback as an interim version and reports it live, then builds the app under the new rules | Halden runs 1 and 2: the rebuilt app was refused by the gate or not ready before the run ended, so the change was never reported live | Halden run 3: the change order arrived 11:22:51 UTC, interim v2 went live and was reported at 11:22:54. The rebuild (v3) was refused (5 of 34), so v2 stayed live. Sim Hours change score stayed 7: the interim hands new cases to a person, it does not apply the new rules | releases/halden-trail-147cfb.jsonl; deliveries/01a27e4e-a3d7-76c2-827e-5d85cc72dd55.jsonl (served by 1.0.0 and 1.1.0) |
| 2026-12-16 | fix: a fix whose file is identical to the current one is not gated; the builder is told so and the next model in the backup chain is asked | Halden run 3: 6 of 8 fix rounds returned exactly 7,603 tokens, the same file; offline, Nemotron 3.5 Super (the backup while Ultra answered 503) gave back the identical file 7 rounds running | Offline replay from run 3's last round: Super's unchanged answer went to Kimi K3.1, the first change in 16 rounds, 6 -> 10 of 35 checks (one check unsafe, so the gate would still refuse it). Kimi took 983 s for that one answer | ledger/halden-trail-147cfb.jsonl (fix tokens_out); tests/test_harness.py::test_a_fix_that_changes_nothing_is_asked_again_of_another_model |
| 2026-12-18 | large and examiner: backups now NVIDIA's Nemotron 3.5 Super, then Nemotron 3 Ultra and Super on OpenRouter's free tier, then Kimi K3.1 Pro | Final run: Nemotron 3 Ultra repeatedly gave back fixes that changed nothing, and one fix stage took 1,032 s; the run ran out of time before fix round 8 and before the change's first fix round | Not measured in a Sim Hours run. Trial on a 9,562-token prompt: Ultra 17 s, Super 7 s on OpenRouter; GLM 5.3 and Gemma 4 31B refused (429, rate-limited upstream). The key has no credit bought (about 50 free requests a day), so they are backups only | config/routes.yaml; ledger/larkspur-pantry-c6d4cb.jsonl (stage fix, 1032.24 s) |
| 2026-12-18 | large and examiner: Nemotron 3 Ultra paid on OpenRouter (":nitro", its own key on an account with credit) as the last backup, after Kimi; a backup whose key is not set is skipped | Run 2 of the Final: NVIDIA's Ultra stopped answering, and the second fix went through every backup and took 1,368 s (ledger), so only 3 fix rounds fit before the release deadline. The front door's log (not in the repository) shows why: the free Ultra was rate-limited (429), the free Super ran out of tokens after 411 s, and Kimi failed twice (500) before answering after 659 s | Not measured in a Sim Hours run yet. Trial 2026-12-18 on the same 9,566-token prompt as the free models: 7.1 s, 839 tokens out, $0.0078 as OpenRouter reported it (free Ultra: 17 s). At $0.30 in and $1.20 out per million tokens a fix call of about 20,000 tokens in and 15,000 out costs about $0.024; the key's limit is $3 a week | config/routes.yaml; ledger/larkspur-pantry-ec092e.jsonl (stage fix: the models that answered and the seconds); tests/test_harness.py::test_a_backup_whose_key_is_not_set_is_skipped |
| 2026-12-19 | large and examiner backups: paid Ultra moved from last to second (after NVIDIA's Super); thinking off on every OpenRouter route (reasoning: {enabled: false}) | Run 3 of the Final (2026-12-18): with thinking on, the free Ultra on OpenRouter sent nothing for 301 s and the free Super spent all 16,000 tokens thinking (226 s); Kimi then took 438 s. Paid Ultra, last in the chain, was never reached | Not measured in a Sim Hours run yet. Trial 2026-12-19 on one short question: reasoning tokens 65 -> 0 on the free Super and 124 -> 0 on paid Ultra, the same answer, 1.9 -> 0.7 s and 4.5 -> 0.9 s | config/routes.yaml; ledger/larkspur-pantry-79db03.jsonl (stage fix) |
| 2026-12-19 | implement, implement_change, fix, fix_change: Claude Sonnet 5.5 on the paid OpenRouter key; backups paid Ultra, NVIDIA's Ultra and Super, Kimi. Builders are told to keep the file to about 600-900 lines | In five Larkspur runs Nemotron 3 Ultra's apps never passed the gate (22 of 36 at best) and NVIDIA's queue took 1 to 17 minutes a call, so few fix rounds fit | Offline on the Final's mold and checks: first build 16 of 28 (Ultra's first build in the Final: 14 of 41), then 17, 15, 17 over three fixes of 23-73 s; $1.23 for the trial, about $0.55 of it in two over-long answers cut off at the limit | evidence/sonnet-trial/ |
| 2026-12-19 | implement and implement_change back to Nemotron 3 Ultra (reasoning low) at 12:03 UTC, fix and fix_change back to Nemotron 3 Ultra (thinking off) at 12:35, during run 6; Sonnet 5.5 stays defined, unused | Run 6: Sonnet 5.5's whole first files were cut off at 24,000 and 32,000 tokens, its repair edits at 16,000, and its fix edits at 16,000 and 32,000 (twice), and the paid key's $3 limit ran out (HTTP 402). A cut-off answer from a route's own model did not move the call to a backup | Ultra wrote run 6's first build in 197 s; its one bug (a Python type where llm_json takes a description) failed all 45 checks and no fix fitted before the release deadline: safe fallback | ledger/larkspur-pantry-b6c710.jsonl (stages implement, fix: the models and their tokens) |
<!-- END GENERATED -->
