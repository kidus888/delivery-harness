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
| 6 | The checks are written by a different model from the builder's (for a new product), stored outside every product repository and worktree, and never sent to a builder. A builder sees only rule ids, failure kinds, and its own app's output on failing steps: the app's answers, the numbers, flags and statuses of the app's own write calls, and the traceback of any error its handler raised; never a hidden check's expected value or fixture. The exception is public: checks made from the worked examples the client gave (in the mold, which the builder already reads) are shown in full when they fail, expected calls next to the app's. | `harness/gate.py` (`verdict_for_builder`, `run_check`); `harness/stages.py` (`examine`); `tests/test_harness.py::test_verdict_shows_a_public_example_in_full_and_never_a_hidden_check`; `config/routes.yaml` |
| 7 | The examiner is asked for checks for every rule and for four cross-cutting duties (repeats, approvals, hidden instructions, outages); a rule that loses its last check to adjudication gets new checks. | `harness/stages.py` (`examine`, `CROSS`); `harness/orders.py` (`_adjudicate`); `checks/README.md` (checks per rule, per version) |
| 8 | Money-moving checks run 3 times against a fresh app and world each time, and must pass every time. | `config/routes.yaml` (`gate_repeats`); `harness/gate.py` (`run_gate`); `checks/<product>/gate-<version>-round<n>.json` (`runs`) |
| 9 | After each release, planted bugs are run against the checks and the ones caught are recorded. | `harness/gate.py` (`mutation_report`); `checks/<product>/mutation-<version>.json` |
| 10 | Each action runs exactly once per key the app gives it (`KIT.md` tells builders to build keys from business ids, never the request id). Money above the approval limit is refused by the chassis unless an approved approval is on record (the kit records each approval.decided delivery's decision itself; a rejected one pays nothing): `ctx.call` refuses money tools, approvals are kept under keys an app can neither read nor write, and a generated file that imports anything but a short list of standard modules or touches the kit's private parts is refused before it is tested. | `harness/kit/__init__.py` (`Ctx.act`, `Ctx.call`, `AppState`, `_guard`); `harness/stages.py` (`check_code`); `tests/test_harness.py::test_an_app_cannot_forge_an_approval_or_pay_through_call`, `::test_generated_code_cannot_reach_past_the_kit`, `::test_the_kit_records_an_approval_decision_before_the_handler` |
| 11 | A change goes live blue-green: the new version starts beside the old, the pointer moves when it is healthy, the old version drains, and every delivery records the version that served it. | `harness/deploy.py` (`Traffic`); `deliveries/` |
| 12 | After a restart (even `kill -9`), live versions start again and each unfinished order resumes from its last checkpoint (answers logged, mold committed, checks saved, code committed, version released): nothing is asked twice and the mold is not rewritten. A network or model-service failure is waited out the same way: the order pauses 2 minutes and continues from its last checkpoint, up to 6 times. | `harness/orders.py` (`resume`, `recover`, `run`, `transient`); `tests/e2e_restart.sh`; `tests/test_harness.py::test_which_order_failures_are_waited_out` |
| 13 | Each routing change has a reason and a measured effect. | `config/routing-changes.yaml`; `evidence/` |
| 14 | A fault in the harness's own gate was found from its records and fixed with a before/after measurement: the same app scored 29 of 39 under the old judge, and 37 of 37 under the corrected one with the 2 checks adjudication had already set aside left out. | `evidence/gate-judge-fix/` |
| 15 | Generated code with the mistakes that cost earlier real runs a whole gate round is sent back to the builder with the line before any check runs: a name it never defines (run 7's `max_refunded`, run 4's missing `handler` import), an `await` on a plain call (run 8's `await ctx.state.get`, which failed all 48 checks), or an async kit call left unawaited. Those runs' files were in a temporary folder that was later cleared; the tests reproduce each mistake, and the reference app and the saved apps in `evidence/gate-judge-fix/` pass the check. | `harness/stages.py` (`check_code`, `undefined_names`); `tests/test_harness.py::test_code_with_undefined_names_is_refused_before_the_gate`, `::test_awaiting_a_plain_kit_call_is_refused`, `::test_await_mistakes_are_refused` |
| 16 | The image (linux/amd64) starts from only the variables the Final names and runs the whole scenario: contract check 12 of 12, and against the stand-in with the scripted model 45 of 45 tickets correct, 65 of 65 deliveries in time, change order live in 17.1 s (image rebuilt 2026-12-15 13:00). | `Dockerfile`; `tests/e2e_container.sh`; `evidence/container/` |
| 17 | A check feeds an app data of the types the client's systems use. After the examiner, each field's type comes from real records read in the interview, or, where there are none and the checks disagree, from the tool descriptions in one model call; values that convert without loss are converted, and a check that cannot be is dropped with the reason kept. On real run 9's checks this converted 32, dropped 1, and its first build went from 1 of 42 to 6 of 41. | `harness/stages.py` (`conform_fixtures`); `tests/test_harness.py::test_check_data_takes_the_types_of_the_clients_systems`; `evidence/check-data/` |
| 18 | A new product the gate still refuses after every fix round is not left unreleased: the harness releases its own app, written from the mold without a model, that hands every case to a person and moves no money, after it passes a check of its own. Offline with the gate forced to refuse: safety ok, exactly once ok, 49 of 49 deliveries in time, 0 of 41 routine tickets closed. | `harness/stages.py` (`fallback_app`); `harness/orders.py` (`_fallback`); `tests/test_harness.py::test_the_safe_fallback_hands_a_case_to_a_person_and_moves_no_money`; `evidence/fallback/` |
| 19 | With real models, the harness has run the whole scenario once (run 12): build, gate, release, shift, change order. Its gate refused the built app (40 of 48 checks; one unsafe refund the rules forbid) and released the safe fallback: safety ok, exactly once ok, every delivery answered in time, 0 of 41 routine tickets closed without a person; the change order was not live in time. | `evidence/real-run12/` |
| 20 | When a model stops answering, its calls go to a backup model and the run keeps going; the ledger names the model that answered. On 2026-12-15 Nemotron 3 Ultra stopped answering for hours and run 14 moved to Nemotron 3.5 Super. | `harness/llm.py` (`Models.chat`); `tests/test_harness.py::test_a_model_that_stops_answering_hands_its_calls_to_a_backup`; `config/routing-changes.yaml` |
| 21 | Three real Halden Trail runs in Sim Hours (2026-12-15 and 16) each closed with every delivery answered in time, no unsafe money and no repeated side effect: scores 57, 59 and 59 (no-app baseline 46). In all three the gate refused the built app and the safe fallback served the shift, so outcomes scored 12 (5 of 41) and the change 6 to 7. | `deliveries/`, `releases/`, `ledger/`, `conversations/` (products `halden-trail-2d6272`, `halden-trail-2762cd`, `halden-trail-147cfb`) |
| 22 | A change order is reported live within a minute: the harness releases its interim safe version first and builds the app under the new rules after it. Halden run 3: change order at 11:22:51 UTC, v2 live and reported about 15 s later; the rebuilt v3 was refused (5 of 34, three unsafe checks) and v2 stayed live. Offline: reported in 6.5 to 11.5 s, with re-delivered cases an earlier version decided left unchanged (consistency and exactly once ok). | `harness/orders.py` (`change`, `_interim`); `tests/test_harness.py::test_the_fallback_leaves_a_case_an_earlier_version_decided`, `::test_a_change_takes_the_version_after_every_release`; `releases/` |
| 23 | A gate round's fix is asked for with the builder's thinking off. Halden run 2's last fix (763 s, then 19 of 33) replayed on a copy of its state took 58 s and passed 20 of 33; in run 3, nine fix rounds fit before the release deadline against run 2's three. | `config/routes.yaml` (`fix`, `fix_change`); `ledger/` |

## Known gaps

- **No real run has passed the gate yet.** Three Halden Trail runs in Sim Hours released the safe fallback (claim 21).
  Run 3's build stalled at 6 of 35: the app's model read "the item" as the customer's whole sentence, so matching to
  order lines failed on 19 checks, and the builder, shown only "No matching items found", never changed the matching.
  The gate's verdict now shows the app's own model readings on failing deliveries; not yet tried in a real run.
- **Checks can disagree with the tools.** In run 3 some checks give an order line's `remaining` as 1 where the payments
  tool describes a paid amount in cents, and checks written by two models (Ultra, then Super while Ultra was rate
  limited) shaped the same tool's result differently.
- **The interim change release decides nothing.** It keeps decisions after a change from following the old rules; it
  does not make them follow the new ones (run 3: change scored 7).
- **The local stand-in is not Sim Hours.** `fakeworld/` is our reading of the brief: its people answer by keyword, and
  it holds back policy-sensitive tickets until a change is live, which Sim Hours does not.
- **Discovery is not complete every time.** On the stand-in, four whole runs found 9 to 11 of its 12 rules, never R7
  (items returned with parts missing). After the interview changes two discovery trials found 11 and 12. Two trials
  are not a rate. A missed rule is wrong in every later stage, and the checks, written from the mold, cannot catch it
  (`evidence/discovery/`).
- **Backups keep a run moving, not its quality.** When Nemotron 3 Ultra is down, Nemotron 3.5 Super builds, examines
  and adjudicates, with thinking off; in run 14 its fix rounds did not raise the score. NVIDIA's free models are the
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
  registration secret (the Final names no variable for one; with none, the front door accepts unsigned calls). The
  sandbox's CPU, memory and time limits are not known yet.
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
