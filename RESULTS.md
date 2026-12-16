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

Halden runs 2 and 3 scored the same on every axis: outcome 12, safety 100, exactly-once 100, availability 100,
consistency 100, discovery 65, change 7. The safe fallback hands every case to a person, so nothing was paid against
policy, nothing was repeated and every delivery was answered. But no routine case closed without a person (outcome
12), and the change scored 7 because the interim release follows no rule, new or old.

## How to read the figures

- **Cost.** NVIDIA's free API charged nothing. The cost columns are what the same tokens would cost at the published
  prices in `config/routes.yaml`. The backups (Nemotron 3.5 Super, Kimi K3.1) have no published price there, so they
  are costed at the conservative default of $3 in and $15 out per million tokens. That is why the rows that name a
  backup cost far more per token than Nemotron 3 Ultra ($0.30 and $1.20).
- **Time.** `seconds` is the sum of each stage run's own time. Examine and implement run in parallel, and a gate round
  runs its checks in parallel, so an order's wall time is shorter than its summed seconds. Wall times from the order
  records: Halden 3's build took 74 minutes from order (10:04:37 UTC) to release (11:18:36), and Halden 2's took 66.
- **Per accepted change.** One change was accepted and went live: Halden 3's, as the interim release v2, released
  11:22:54 UTC, 3 s after the change order arrived. That order's $2.45 is almost all the rebuild (v3) that the gate
  refused; the interim itself needs no model call.
- **Per delivery.** Every delivery was served by a safe fallback version, which calls no model, so the model cost per
  delivery is $0.00. Counting what each run spent building and changing the app: Halden 1 $0.046, Halden 2 $0.014,
  Halden 3 $0.115 per delivery (47 deliveries each).

## What changed since Halden run 3 (not yet measured in Sim Hours)

- `ctx.llm_pick`: the app asks which order lines a customer means and gets ids back, instead of matching names. Run
  3's apps failed 19 checks on "No matching items found". With the real reading model it chose correctly in 6 of 6
  test messages (`tests/test_harness.py::test_llm_pick_matches_ids_loosely_and_takes_the_only_option` for the matching).
- One reference record per read tool, written before the checks. Run 3's checks disagreed on what `remaining` means
  (29 order lines a count, 15 cents). Rewritten with the reference, 12 of 12 lines used cents.
- A build that runs out of budget releases the safe fallback instead of nothing (sandbox rehearsal:
  `tests/e2e_container.sh` with `BUDGET=0.05`).

<!-- GENERATED: scripts/report.py -->
Generated from `ledger/`, `deliveries/` and `releases/`. Costs are measured where the provider reports cost and otherwise computed from reported tokens at the published prices in `config/routes.yaml`.

### Cost and time per stage

| stage | harness | model | stage runs | model calls | tokens in | tokens out | cost USD | seconds | errors |
|---|---|---|---|---|---|---|---|---|---|
| analyse | native | nvidia/nemotron-3-ultra-550b-a55b | 4 | 23 | 108212 | 50678 | 0.0933 | 1799.8 | 0 |
| analyse_change | native | nvidia/nemotron-3-ultra-550b-a55b | 3 | 6 | 26048 | 19841 | 0.0316 | 857.3 | 0 |
| deploy | native | - | 5 | 0 | 0 | 0 | 0.0 | 6.8 | 0 |
| evaluate | gate | - | 46 | 0 | 0 | 0 | 0.0 | 2546.0 | 0 |
| examine | examiner | nvidia/nemotron-3-ultra-550b-a55b | 28 | 121 | 641710 | 632449 | 0.9515 | 2653.9 | 0 |
| examine | examiner | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 3 | 82 | 478329 | 248726 | 2.2383 | 934.3 | 0 |
| examine_change | examiner | nvidia/nemotron-3-ultra-550b-a55b | 3 | 12 | 97360 | 81614 | 0.1271 | 323.0 | 0 |
| examine_change | examiner | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 3 | 73 | 474222 | 163641 | 1.7939 | 915.9 | 0 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b | 7 | 8 | 134705 | 53279 | 0.1043 | 2091.5 | 0 |
| fix | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 1 | 4 | 83392 | 39411 | 0.8413 | 371.1 | 0 |
| fix_change | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 2 | 3 | 60904 | 34979 | 0.7074 | 366.2 | 0 |
| implement | mini | nvidia/nemotron-3-ultra-550b-a55b | 19 | 25 | 323600 | 292094 | 0.4476 | 7450.1 | 0 |
| implement | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 5 | 7 | 130484 | 57271 | 1.0569 | 644.6 | 0 |
| implement_change | mini | nvidia/nemotron-3-ultra-550b-a55b | 2 | 5 | 70543 | 42901 | 0.0726 | 950.6 | 0 |
| implement_change | mini | nvidia/nemotron-3-ultra-550b-a55b (backup nvidia/nemotron-3.5-super-vl-120b-a12b: nvidia/nemotron-3-ultra-550b-a55b was not answering) | 2 | 2 | 29557 | 13278 | 0.2878 | 136.5 | 0 |
| plan | native | poolside/laguna-xs-2.1 | 7 | 7 | 29815 | 3947 | 0.0023 | 58.0 | 0 |
| **total** |  |  | 140 | 378 | 2688881 | 1734109 | 8.756 | 22105.5 | 0 |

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

### Per delivery

| record | deliveries | median s | p95 s | max s | model calls | tokens in | tokens out | model cost per delivery USD | served by version | errors |
|---|---|---|---|---|---|---|---|---|---|---|
| deliveries/01a27b38-d243-7017-a5ad-bb93c69f3660.jsonl | 47 | 1.046 | 35.275 | 49.948 | 0 | 0 | 0 | 0.0 | 1.0.0: 47 | 0 |
| deliveries/01a27dc2-a452-705c-8bec-c078070a9cfd.jsonl | 47 | 2.979 | 12.242 | 26.132 | 0 | 0 | 0 | 0.0 | 1.0.0: 47 | 1 |
| deliveries/01a27e4e-a3d7-76c2-827e-5d85cc72dd55.jsonl | 47 | 5.336 | 22.514 | 28.427 | 0 | 0 | 0 | 0.0 | 1.0.0: 24, 1.1.0: 23 | 0 |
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
<!-- END GENERATED -->
