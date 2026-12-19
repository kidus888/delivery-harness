# Evidence

Measurements behind the routing changes (`config/routing-changes.yaml`) and the claims in `CLAIMS.md`. All of it
comes from runs against the local stand-in for Sim Hours (`fakeworld/`), Halden Trail scenario, 2026-12-14.

## examiner-trial/

The examiner task for one rule (R2, the 31–60 day credit window), the same prompt for each model, 3 checks asked
for. Made with `scripts/examiner_trial.py`. `trial-<model>.txt` is the raw answer; `trial-<model>.json` holds the
checks that pass `valid_check` (empty: none did).

| model | time | valid checks | note |
| --- | --- | --- | --- |
| poolside/laguna-xs-2.1 | — | 0 | its checks asserted idempotency keys and reply wording |
| nvidia/nemotron-3-ultra-550b-a55b | 129 s | 3 of 3 | |
| mistralai/mistral-large-4-1t-a52b, reasoning_effort low | 553 s | 3 of 3 | day counts across a leap year computed correctly |
| kimi-k3.1-pro | — | 0 | ran out of its 12,000 tokens while reasoning |
| minimax-m3.1-flash | — | 0 | no JSON (empty answer) |

GLM timed out and left no file. The Mistral answer kept here is the one made with `reasoning_effort: low`; an earlier
call at the default effort also gave 3 of 3 valid checks, in 633 s.

## gate-judge-fix/

How one change to the gate's judge changed the score of the same code.

- `old-judge-gate-round1..4.json`: a rebuild of run 5's product (same mold, same 39 checks as written) with four
  build/fix rounds. Every round: 29 of 39, the same 10 checks failing.
- Reading those 10 checks (`run5-checks-v1.json`) showed three causes, two of them in the harness, not the app:
  1. C21, C22, C24, C31, C33 expected `handled` where the app answered `deferred` while waiting for an approval or a
     customer. The brief's own worked example answers `deferred` there. The examiner prompt never defined the
     statuses.
  2. C28, C29, C30 (the same ticket delivered again) forbade writes, and the judge looked for forbidden writes across
     the whole check, so the first delivery's refund counted against the second.
  3. C17, C18 expected a refund for a defective item; the mold's R3 says "offer a replacement first". Run 5's
     adjudication had already set these two aside (`quarantined` in `run5-checks-v1.json`).
- `new-judge-round1-app.json` and `new-judge-round4-app.json`: the round 1 and round 4 apps (`app-round1.py`,
  `app-round4.py`) gated again with the corrected judge (handled and deferred both count as accepted; `forbid` looks
  only at the step's own writes) against the adjudicated checks: 34 of 37, then 37 of 37. The round 1 failures are
  real (it paid after an approval without passing the approval on).

## discovery/

The mold and the logged interview of whole runs 4 to 7 with real models against the stand-in (2026-12-14). The
stand-in's policy has 12 rules (R1–R12, `fakeworld/scenario.py`); its people answer by keyword.

| run | rules in the mold | missing | questions (of them in the coverage sweep) | defaults marked |
| --- | --- | --- | --- | --- |
| run4 | 11 | R7 | 55 (32) | 12 |
| run5 | 9 | R7, R8, R12 | 56 (48) | 8 |
| run6 | 10 | R7, R9 | 56 (48) | 10 |
| run7 | 10 | R7, R12 | 32 (0) | 9 |
| run8 | 11 | R7 | 56 (24) | not recorded |

Run 8 ran with the interview changes below; its files were in a temporary folder that was cleared before they were
copied here, so its row comes from the run's log as read during the run.

No question in runs 4 to 7 asked about items returned with parts missing (R7). Run 7's log shows why questions were
wasted: long questions about several things got an answer about the first thing only, and one was sent twice. Its
coverage sweep asked nothing (a failed sweep was not logged then; it is now).
Changes after run 7: one subject per question; the sweep is given every data field seen in the probes and asks
about each one nobody explained; each sweep topic goes to the people likely to know it (at least two) instead of
everyone, so its questions cover more topics; an empty first round is planned again; the sweep has room to answer.
Measured with `scripts/discovery_trial.py` (interview and mold only):

| trial | rules in the mold | missing | questions (sweep) | defaults marked |
| --- | --- | --- | --- | --- |
| trial1 | 11 | R12 | 56 (24) | 7 |
| trial2 | 12 | none | 56 (40) | 13 |

## builder-trial/

The same rebuild as `gate-judge-fix/` (run 5's mold and adjudicated checks, corrected judge), with a faster builder:
Nemotron 3.5 Super (`nvidia/nemotron-3.5-super-vl-120b-a12b`). At `reasoning_effort: low` it spent its whole 24,000
and then 32,000 tokens reasoning and gave no answer (three calls of 177–235 s). With thinking switched off
(`chat_template_kwargs: {enable_thinking: false}`), whole-file calls took 39–92 s:

| builder | round 1 | last round | builder time |
| --- | --- | --- | --- |
| Nemotron 3 Ultra, reasoning low (`gate-judge-fix/`) | 34/37 | 37/37 (round 4) | 91 minutes in 11 calls |
| Nemotron 3.5 Super, thinking off (`super-nothink-*`) | 28/37 | 30/37 (round 3) | 7 minutes in 8 calls |

Super stays on Ultra's route for new products; it stopped on the cases Ultra's round 1 also failed (paying after an
approval) and on label calls its checks forbid.

## llm-pick/

`ctx.llm_pick` (the kit helper an app uses to find which order lines a customer means) against the real reading
model, Laguna XS 2.1 on NVIDIA, 2026-12-17. `run.py` makes `result.json`. The first two messages are the ones Halden
run 3's app answered "No matching items found" for (checks C08 and C01). Result: 8 of 8 right.

Before that result, two changes. A first version (6 cases, no shipping line) had 5 of 6 right; the miss was the
message with a hidden instruction, where the model named no line. Then a replay of run 3 showed the builder passing
the shipping line to `llm_pick` with the product, so "the only option" never applied and 8 checks asked the customer
which item. The reading model is now told to take the only option a customer could be returning (not shipping or a
fee), and two cases with a shipping line were added.

## final-replay/

Not from the stand-in: offline replays on the Final's own mold and checks (Larkspur Pantry, 2026-12-18), testing the
calendar helpers, the adjudication of checks that expect values their records do not hold, and KIT.md rule 8.
Details in `final-replay/README.md` (claims 33 to 35).

## run3-replay/

Run 3's best v1 code (product commit b1b112c, 10 of 28 in its last round) and its checks, with missing read results
filled from the reference records (`scripts/rebuild.py --conform`, claim 39), then three fix rounds
(`fix-rounds.log`): 10, 11, 10, 10 of 28. `gate-start-filled.json` and `gate-after-3-fixes.json` are the gate records.

## real-run13/ and real-run14/

The front door's log of real runs 13 and 14 against NVIDIA's models (2026-12-15), cited by the routing changes of that
day: run 13's examiner calls failing with HTTP 410 (Mistral Large 4 retired), run 14's move to the backup models when
Nemotron 3 Ultra stopped answering.
