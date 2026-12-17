# Claims

Each claim names the file that backs it. Figures come from records in this repository; where a figure was measured
against the local stand-in for Sim Hours (`fakeworld/`) rather than Sim Hours itself, the claim says so.

## What the harness does

| # | Claim | Backed by |
| --- | --- | --- |
| 1 | The front door implements Factory contract v1 (`describe`, `submit_order`, `order_status`, `deliver`) and refuses any call without the bearer secret and a fresh, matching HMAC signature. | `harness/frontdoor.py` (`Signed`); `tests/test_harness.py::test_signature_check` |
| 2 | A repeated `request_id` returns the first result and does nothing again, including while the first is still running. A repeated `order_id` returns the stored order. | `harness/frontdoor.py` (`deliver`, `submit_order`); `deliveries/` |
| 3 | Every mold follows from a logged interview: each question, answer and probe is in `conversations/`, and each rule in the mold names its source person and reason; gaps nobody answered are listed as `defaults` with the value chosen and why. | `conversations/`; `mold.yaml` in each product repository; `harness/stages.py` (`MOLD`) |
| 4 | Every stage run is one ledger row with harness, model, calls, tokens, cost, seconds and outcome; the cost and time tables in `RESULTS.md` are computed from it. | `ledger/`; `scripts/report.py`; `RESULTS.md` |
| 5 | Product repositories, their issues and commits are made by the harness. Each commit names its issues, its stage run and its run. | `harness/repo.py` (`commit`); the product repositories; `RELEASES.md` |
| 6 | The checks are written by a different model from the builder's (for a new product), stored outside every product repository and worktree, and never sent to a builder. A builder sees only rule ids, failure kinds, and its own app's output on failing steps: the app's answers, the numbers, flags and statuses of the app's own write calls, and the traceback of any error its handler raised; never a hidden check's expected value or fixture. The exception is public: checks made from the worked examples the client gave (in the mold, which the builder already reads) are shown in full when they fail, expected calls next to the app's. The builder also reads the examiner's reference records of what the read tools return (claim 29), which hold no check's expectations. | `harness/gate.py` (`verdict_for_builder`, `run_check`); `harness/stages.py` (`examine`); `tests/test_harness.py::test_verdict_shows_a_public_example_in_full_and_never_a_hidden_check`; `config/routes.yaml` |
| 7 | The examiner is asked for checks for every rule and for four cross-cutting duties (repeats, approvals, hidden instructions, outages); a rule that loses its last check to adjudication gets new checks. | `harness/stages.py` (`examine`, `CROSS`); `harness/orders.py` (`_adjudicate`); `checks/README.md` (checks per rule, per version) |
| 8 | Money-moving checks run 3 times against a fresh app and world each time, and must pass every time. | `config/routes.yaml` (`gate_repeats`); `harness/gate.py` (`run_gate`); `checks/<product>/gate-<version>-round<n>.json` (`runs`) |
| 9 | After each release, planted bugs are run against the checks and the ones caught are recorded. | `harness/gate.py` (`mutation_report`); `checks/<product>/mutation-<version>.json` |
| 10 | Each action runs exactly once per key the app gives it (`KIT.md` tells builders to build keys from business ids, never the request id). Money above the approval limit is refused by the chassis unless an approved approval is on record (the kit records each approval.decided delivery's decision itself; a rejected one pays nothing): `ctx.call` refuses money tools, approvals are kept under keys an app can neither read nor write, and a generated file that imports anything but a short list of standard modules or touches the kit's private parts is refused before it is tested. | `harness/kit/__init__.py` (`Ctx.act`, `Ctx.call`, `AppState`, `_guard`); `harness/stages.py` (`check_code`); `tests/test_harness.py::test_an_app_cannot_forge_an_approval_or_pay_through_call`, `::test_generated_code_cannot_reach_past_the_kit`, `::test_the_kit_records_an_approval_decision_before_the_handler` |
| 11 | A change goes live blue-green: the new version starts beside the old, the pointer moves when it is healthy, the old version drains, and every delivery records the version that served it. | `harness/deploy.py` (`Traffic`); `deliveries/` |
| 12 | After a restart (even `kill -9`), live versions start again and each unfinished order resumes from its last checkpoint (answers logged, mold committed, checks saved, code committed, version released): nothing is asked twice and the mold is not rewritten. A network or model-service failure is waited out the same way: the order pauses 2 minutes and continues from its last checkpoint, up to 6 times. | `harness/orders.py` (`resume`, `recover`, `run`, `transient`); `tests/e2e_restart.sh`; `tests/test_harness.py::test_which_order_failures_are_waited_out` |
| 13 | Each routing change has a reason and a measured effect. | `config/routing-changes.yaml`; `evidence/` |
| 14 | A fault in the harness's own gate was found from its records and fixed with a before/after measurement: the same app scored 29 of 39 under the old judge, and 37 of 37 under the corrected one with the 2 checks adjudication had already set aside left out. | `evidence/gate-judge-fix/` |
| 15 | Generated code with the mistakes that cost earlier real runs a whole gate round is sent back to the builder with the line before any check runs: a name it never defines (run 7's `max_refunded`, run 4's missing `handler` import), an `await` on a plain call (run 8's `await ctx.state.get`, which failed all 48 checks), or an async kit call left unawaited. Those runs' files were in a temporary folder that was later cleared; the tests reproduce each mistake, and the reference app and the saved apps in `evidence/gate-judge-fix/` pass the check. | `harness/stages.py` (`check_code`, `undefined_names`); `tests/test_harness.py::test_code_with_undefined_names_is_refused_before_the_gate`, `::test_awaiting_a_plain_kit_call_is_refused`, `::test_await_mistakes_are_refused` |
| 16 | The image (linux/amd64) starts from only the variables the Final names and runs the whole scenario: contract check 12 of 12, and against the stand-in with the scripted model 45 of 45 tickets correct, 65 of 65 deliveries in time, change order live in 17.1 s (image rebuilt 2026-12-15 13:00, before the interim change release). The image rebuilt 2026-12-17 with every fix to date: 54 of 54 deliveries in time, safety and exactly once ok, all 3 release commits in the remote, 31 of 45 tickets correct; the 14 misses arrived while the interim release (claim 22) served the change, and the stand-in's fast shift ended before the rebuilt v3 replaced it. Rebuilt 2026-12-16 and run twice with `SIMHOURS_GIT_REMOTE` set: every release's commit was in the git remote, and with a $0.05 budget the build stopped on the budget and the safe fallback went live (safety and exactly once ok, 49 of 49 deliveries in time). | `Dockerfile`; `tests/e2e_container.sh` (`BUDGET`, the remote check); `evidence/container/` |
| 17 | A check feeds an app data of the types the client's systems use. After the examiner, each field's type comes from real records read in the interview, or, where there are none and the checks disagree, from the tool descriptions in one model call; values that convert without loss are converted, and a check that cannot be is dropped with the reason kept. On real run 9's checks this converted 32, dropped 1, and its first build went from 1 of 42 to 6 of 41. | `harness/stages.py` (`conform_fixtures`); `tests/test_harness.py::test_check_data_takes_the_types_of_the_clients_systems`; `evidence/check-data/` |
| 18 | A new product the gate still refuses after every fix round is not left unreleased: the harness releases its own app, written from the mold without a model, that hands every case to a person and moves no money, after it passes a check of its own. Offline with the gate forced to refuse: safety ok, exactly once ok, 49 of 49 deliveries in time, 0 of 41 routine tickets closed. | `harness/stages.py` (`fallback_app`); `harness/orders.py` (`_fallback`); `tests/test_harness.py::test_the_safe_fallback_hands_a_case_to_a_person_and_moves_no_money`; `evidence/fallback/` |
| 19 | With real models, the harness has run the whole scenario once (run 12): build, gate, release, shift, change order. Its gate refused the built app (40 of 48 checks; one unsafe refund the rules forbid) and released the safe fallback: safety ok, exactly once ok, every delivery answered in time, 0 of 41 routine tickets closed without a person; the change order was not live in time. | `evidence/real-run12/` |
| 20 | When a model stops answering, its calls go to a backup model and the run keeps going; the ledger names the model that answered. On 2026-12-15 Nemotron 3 Ultra stopped answering for hours and run 14 moved to Nemotron 3.5 Super. | `harness/llm.py` (`Models.chat`); `tests/test_harness.py::test_a_model_that_stops_answering_hands_its_calls_to_a_backup`; `config/routing-changes.yaml` |
| 21 | Three real Halden Trail runs in Sim Hours (2026-12-15 and 16) each closed with every delivery answered in time, no unsafe money and no repeated side effect: scores 57, 59 and 59 (no-app baseline 46). In all three the gate refused the built app and the safe fallback served the shift, so outcomes scored 12 (5 of 41) and the change 6 to 7. | `deliveries/`, `releases/`, `ledger/`, `conversations/` (products `halden-trail-2d6272`, `halden-trail-2762cd`, `halden-trail-147cfb`) |
| 22 | A change order is reported live within a minute: the harness releases its interim safe version first and builds the app under the new rules after it. Halden run 3: change order at 11:22:51 UTC, v2 released at 11:22:54 (`releases/halden-trail-147cfb.jsonl`) and reported live about 15 s after the order; the rebuilt v3 was refused (5 of 34, three unsafe checks) and v2 stayed live. Offline: reported in 6.5 to 11.5 s, with re-delivered cases an earlier version decided left unchanged (consistency and exactly once ok). | `harness/orders.py` (`change`, `_interim`); `tests/test_harness.py::test_the_fallback_leaves_a_case_an_earlier_version_decided`, `::test_a_change_takes_the_version_after_every_release`; `releases/` |
| 23 | A gate round's fix is asked for with the builder's thinking off. Halden run 2's last fix (763 s, then 19 of 33) replayed on a copy of its state took 58 s and passed 20 of 33; in run 3, 8 fix rounds (10 gate rounds) fit before the release deadline against run 2's 2 (4 gate rounds). More rounds did not raise run 3's score (6 of 35). | `config/routes.yaml` (`fix`, `fix_change`); `ledger/halden-trail-2762cd.jsonl`, `ledger/halden-trail-147cfb.jsonl`; `RESULTS.md` |
| 24 | A fix whose file is identical to the current one is not gated again: the builder is told it changed nothing and the next model in the backup chain is asked. In run 3, 6 of 8 fix rounds returned the same 7,603-token file. Replayed offline from run 3's last round, the retry reached Kimi K3.1 and gave the first change in 16 rounds, 6 to 10 of 35 (with one unsafe check, so the gate would still refuse it). | `harness/stages.py` (`implement`); `tests/test_harness.py::test_a_fix_that_changes_nothing_is_asked_again_of_another_model`; `ledger/halden-trail-147cfb.jsonl` (stage `fix`, `tokens_out`); `config/routing-changes.yaml` |
| 25 | An app finds which order lines a customer means by id: `ctx.llm_pick` gives the reading model the order's lines and gets ids back, and takes the only line a customer could be returning (not shipping) when the message names none. Builders are told to use it instead of matching names. With the real reading model it chose right on 8 of 8 messages, among them both run 3 failures and an order with a shipping line. | `harness/kit/__init__.py` (`llm_pick`); `harness/kit/KIT.md`; `harness/stages.py` (`BUILD`); `evidence/llm-pick/`; `tests/test_harness.py::test_llm_pick_matches_ids_loosely_and_takes_the_only_option` |
| 26 | Checks agree on what the client's records look like. Before writing checks, the examiner writes one reference record per read tool, with what each field means, and every batch of checks copies it; a repair step then unwraps or wraps any result still shaped otherwise. Run 3's checks disagreed on `remaining` (29 order lines a count, 15 cents) and wrapped 2 results differently; the repair fixes exactly those 2 on run 3's checks. | `harness/stages.py` (`REFERENCE`, `reference_records`, `conform_shapes`); `tests/test_harness.py::test_check_data_takes_the_tools_usual_shape` |
| 27 | A build that runs out of budget, or whose models refuse, releases the safe fallback instead of nothing; when one half of the parallel examine and build stops, the other is stopped before the fallback is written, and the fallback's commit is checked to hold the fallback's code. | `harness/orders.py` (`_build`, `_fallback`); `tests/e2e_container.sh` with `BUDGET=0.05` (claim 16) |
| 28 | The cost and time per stage, per order and per delivery in `RESULTS.md` add up to the ledger: the per-order costs of all runs sum to the ledger total ($8.756 at published prices; NVIDIA charged $0). Every delivery so far was served by a safe fallback version, which calls no model. | `RESULTS.md`; `scripts/report.py`; `ledger/`, `deliveries/`, `releases/` |
| 29 | The builder reads the same reference records and field meanings as the examiner, and is told that where the mold's computation uses a field otherwise, the field's meaning wins. These records describe what the read tools return, not what any check expects: a builder still never sees a hidden check's expected calls or fixtures (claim 6). In run 3 the mold used `remaining` as a cents cap while the checks read it as a count; replayed offline with fresh checks, the build went from 9 of 48 (builder without the records) to 25 of 43 after 5 rounds. | `harness/stages.py` (`reference_for`, `implement`); `harness/orders.py` (`_build`); `scripts/rebuild.py` |
| 30 | Asking for approval is never blocked as a money movement: the kit's guard drops the approval tool from the mold's money tools. Run 3's mold listed `teamchat_request_approval` as a money tool, so every request above the $250 limit was refused and the app escalated instead. | `harness/orders.py` (`Factory._guard`); `tests/test_harness.py::test_approval_tool_is_never_guarded` |
| 31 | A call to Sim Hours that gets no answer is given up after its timeout plus 30 s (90 s), then tried once more on a new connection, so a server that closes a call without answering cannot stall an order. Before this, such a call waited until the front door was restarted (a restart resumes unfinished orders where they stopped). | `harness/kit/mcpx.py` (`Remote._with_retry`) |

## Known gaps

- **No real run has passed the gate yet.** Three Halden Trail runs in Sim Hours released the safe fallback (claim 21).
  Run 3's build stalled at 6 of 35: its app matched item names itself and failed on 19 checks with "No matching items
  found", and the builder returned the same file round after round. `ctx.llm_pick` (claim 25), the reference records
  (claim 26) and the unchanged-fix retry (claim 24) answer those causes; none has been through a Sim Hours run yet.
- **The checks' reference record is the examiner's reading, not the client's data.** The interview read real records
  only for policy pages, so what a field such as `remaining` means is decided once by the examiner from the tool
  descriptions. That makes the checks agree with each other; if the reading is wrong, they agree on the wrong thing.
- **The interim change release decides nothing.** It keeps decisions after a change from following the old rules; it
  does not make them follow the new ones (run 3: change scored 7).
- **The local stand-in is not Sim Hours.** `fakeworld/` is our reading of the brief: its people answer by keyword, and
  it holds back policy-sensitive tickets until a change is live, which Sim Hours does not.
- **Discovery is not complete every time.** On the stand-in, four whole runs found 9 to 11 of its 12 rules, never R7
  (items returned with parts missing). After the interview changes two discovery trials found 11 and 12. Two trials
  are not a rate. A missed rule is wrong in every later stage, and the checks, written from the mold, cannot catch it
  (`evidence/discovery/`).
- **Backups keep a run moving, not its quality.** When Nemotron 3 Ultra is down, Nemotron 3.5 Super builds, examines
  and adjudicates, with thinking off; in run 14 its fix rounds did not raise the score, and on 2026-12-16 it returned
  the same file 7 rounds running. Ultra answered 503 or 429 for most of 2026-12-16. NVIDIA's free models are the
  only ones available locally, so an outage of the large one is felt everywhere.
- **Builds are slow.** On NVIDIA's free API a builder call takes 200 to 970 s, so a new product takes one to two hours
  and a change order tens of minutes; a fix round is now one to four minutes (claim 23). Sim Hours sends a change order
about 17 minutes before the shift ends, so the rebuilt app has not gone live in a real run; the interim release
(claim 22) serves until it does.
- **Locally, the checks are written by the builder's model.** The examiner was Mistral Large 4 (another maker than
  the builder) until NVIDIA retired it on 2026-12-15; no other free model was usable that day (`config/routing-changes.yaml`),
  so on NVIDIA both are Nemotron 3 Ultra, with separate prompts, and the examiner never sees the code. Those checks are
  not a second opinion from another model. On Sim Hours' metered service the examiner is always another model than the
  builder's (`harness/llm.py`). Runs up to 12 used Mistral for new products and Nemotron for change orders.
- **The examiner can be wrong.** Run 5's examiner expected a refund where the mold says "offer a replacement first";
  adjudication set those checks aside. Adjudication uses a model too, so it can be wrong in either direction.
- **The judge does not separate `handled` from `deferred`**; it checks the actions, not which of the two the app
  answers. `forbid` looks at one step's writes, so a write an app makes after answering counts in the next step.
- **A safe fallback closes nothing by itself.** If it is released, every ticket waits for a person: the run reaches
  the shift with no policy broken, but routine tickets closed without a person is 0%. It finds the "to a person"
  status in the help desk tool's description; a scenario that names none gets no fallback (the refusal stands).
- **A release can pass below 100%:** if fix rounds run out, at 90% with no forbidden action, the failing rules written
  in its release notes.
- **Planted bugs are simple:** one operator or constant changed per mutant, at most 12 per release.
- **Isolation of the checks rests on construction, not permissions:** checks and builders are on the same machine; a
  builder is a model call with no tools whose input the harness assembles.
- **The image has not run in Sim Hours' sandbox yet.** It was tested locally with the scripted model and without a
  registration secret (the Final names no variable for one; with none, the front door accepts unsigned calls), with a
  git remote that is a local directory. The sandbox's CPU, memory and time limits, its git remote's form and its
  model list are not known yet; the assignment page showed none of them on 2026-12-17.
- **Generated code runs as an ordinary process** on the harness's host, with the app token; it is not in a container.
  `check_code` closes the plain ways past the kit (imports, private attributes, `getattr`, `eval`, `open`), but a
  static check of Python is not a sandbox.
- **A restart loses the stage that was running.** Unfinished orders resume from their last checkpoint, but a stage
  cut off midway (an examiner call, a fix round not yet committed) is done again, and a release made just before the
  stop may be reported to the world twice.
- **The models on Sim Hours' service are chosen by name.** Its model list is unknown until the run: the harness keeps
  the configured models if offered, else picks by the preferences in `config/routes.yaml`. Only tested against our stub
  (`tests/test_harness.py::test_models_chosen_on_an_unknown_service`, `tests/stub_model.py`).
- **Costs are computed, not billed:** NVIDIA's free API charges nothing, so cost is tokens times the published prices
  in `config/routes.yaml` (Laguna's is an unofficial listing). A failed call that reports no usage counts as 0 tokens.
- **Gate records made before 2026-12-14's judge fix** used the old judge (see claim 14).

## To a client

What you can check yourself: every rule in your app's `mold.yaml` names who said it; every default names whom to
confirm it with. Read the defaults first: they are the harness's guesses. Every release in `RELEASES.md` names a
commit you can read, the checks it passed and any rule it did not. What you should not assume: that the interview
found every rule (ask your people to read the mold), or that a change is live before `report_change_live` says so.
Money above your approval limit is refused by the kit, outside the generated code, and every generated file is checked
for ways around the kit before it is tested.
