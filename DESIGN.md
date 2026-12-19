# Design

One process, `harness/frontdoor.py`, is the front door, the factory and the traffic channel. Each released version of
each product runs as its own child process. State is in SQLite (`var/harness.db`); everything graded is also written
as JSONL (`ledger/`, `conversations/`, `deliveries/`, `releases/`). After a restart, live versions start again and each
unfinished order resumes from its last checkpoint: answers logged, mold committed, checks saved, code committed.

## Front door

An MCP server (Streamable HTTP, stateless, JSON responses) with the four tools of Factory contract v1. A POST must be
signed the Standard Webhooks way with the registration secret (`webhook-id`, `webhook-timestamp` within 5 minutes,
`webhook-signature: v1,<base64 HMAC-SHA256 of "id.timestamp.body">`, the key from `whsec_<base64>`); anything else gets
401 before MCP sees it, and a repeated `webhook-id` gets its first answer again. `submit_order` stores the order and runs
it in the background (the same `order_id` in the same run returns the stored answer). Sim Hours reuses a scenario's order
ids (`halden-order-1`) and ticket ids (`TK-101`) in every run: an order from a new `run_id`, or a delivery for another
product, files the earlier records under their old run or product and starts fresh. `deliver` is idempotent on `request_id`: a
finished request returns its stored result, and a request still running is awaited, never run twice.

## Discovery and the mold

Stage `analyse`. The analyst plans rounds of up to 8 questions to the client's people and up to 6 read-only probes of
the practice services, seeing every earlier answer, until it says another round would teach nothing (at most 7 rounds).
A coverage sweep then puts each topic still open to every person, because each person knows only their own area. The
interview uses at most 56 of the 60 questions the world allows. Every question and answer is in
`conversations/<product>.jsonl` with its round.

A second call writes `mold.yaml`: purpose, delivery kinds and fields, rules (id, exact text, source person, reason), the
computation order, hand-off, and **defaults**: each gap nobody answered, with the safe value chosen, why, and whom to
confirm it with. The harness adds the services' real input schemas and sample results. A change order amends the mold;
changed rules are replaced whole and the change is kept under `changes`.

## Stages and routing

`config/routes.yaml` names a harness and a model per stage; each stage run writes one ledger row (product, order, run,
stage, harness, model, calls, tokens, cost, seconds, outcome, commit). Changes and their measured effect are in
`config/routing-changes.yaml`.

| Stage | Harness | Model | Why |
| --- | --- | --- | --- |
| analyse | native | Nemotron 3 Ultra | Few calls; a rule missed here is wrong in every later stage |
| plan | native | Laguna XS 2.1 | Splitting a mold into issues is clerical |
| examine | examiner | Nemotron 3 Ultra (Mistral Large 4 until NVIDIA retired it on 2026-12-15) | 3 of 3 valid checks in the trial where Laguna gave 0 (`evidence/examiner-trial/`). Its own prompt; it never sees the code. On a metered service the examiner is always another model than the builder's; locally no other free model was usable (see `config/routing-changes.yaml`) |
| examine_change | examiner | Nemotron 3 Ultra | During a live shift speed decides: Mistral took about 10 minutes a call |
| implement | mini | Nemotron 3 Ultra, low reasoning | Strong enough to converge (37 of 37 in `evidence/gate-judge-fix/`) |
| fix, fix_change | mini | Nemotron 3 Ultra, thinking off | A gate round's fix. Halden run 2's fix calls took 247 to 516 s at low reasoning, so 4 gate rounds fit before the release deadline; the same fix replayed with thinking off took 58 s and passed 20 of 33 checks against 19 (`config/routes.yaml`) |
| analyse_change, implement_change | native, mini | Nemotron 3 Ultra | A change's own routes, so a change built during the shift can be given a faster model (`evidence/builder-trial/`) without touching new builds |
| evaluate | gate | none | Runs checks; no model judges |
| intake | kit | Laguna XS 2.1 | The live app's reading of customer text, once per ticket, cached |

All model calls are streamed: NVIDIA ended non-streamed calls at about five minutes. On a metered service whose models
we do not choose (the sandbox, or an order's `model_gateway`), the harness reads the service's model list and picks
per role by `gateway_prefer` in `config/routes.yaml`, never giving the examiner the builder's model when another fits.
A substituted model gets no model-specific settings and, without a listed price, a conservative default price.

Backups (`backup` in `config/routes.yaml`): when a model fails twice in a row for want of service (silence, 5xx, 410,
429, no connection), its calls go to the first backup, and calls in the next 15 minutes go there directly; a backup
that thinks until its token limit with no answer passes the call to the next one. The ledger names the model that
answered. Nemotron 3 Ultra stopped answering on 2026-12-15 from about 17:00 (UTC+3) for hours; its backups are
Nemotron 3.5 Super (thinking off: with thinking on it spent all 16,000 tokens of a fix round thinking), then Nemotron 3
Ultra paid on OpenRouter (its own key, `OPENROUTER_PAID_API_KEY`), then the free Ultra and Super on OpenRouter (thinking
off), then Kimi K3.1 Pro (overloaded most of 2026-12-15). A backup whose key is not set is skipped. A backup keeps a run
moving; it is weaker: in run 14 Super's fix rounds did not raise the score. Not on a metered service, where the
service's own models are chosen per role. Claude Sonnet 5.5 was the builder for the last Larkspur run (2026-12-19) and
is still defined in `config/routes.yaml`, unused: its files and edits ran past every output limit and spent the paid
key (`RESULTS.md`, `config/routing-changes.yaml`).

`mini` is the harness's own builder: model calls that return `app/handlers.py`. Its input is the mold, `KIT.md` (the
chassis API) and the issues; on a fix round, the current file and the gate's verdict, and it answers with
search/replace edits (the whole file if edits fail twice, and for the rest of the order once an edit answer is cut off
at its token limit: Nemotron 3 Ultra's edit answers ran out in runs 7, 10 and 12 after 6 to 9 minutes, and its
whole-file answers then took 2 to 3). It has no tools and no filesystem. A file that does not
compile, uses a name it never defines (pyflakes), awaits a plain call or forgets to await an async one, or reaches
past the kit is sent back before any check runs: each of these cost a real run a whole gate round (runs 4, 7, 8). Generated code only
decides; the chassis in `kit/` does what must never be wrong:
- **Exactly once:** `ctx.act(tool, key)` runs once per business key, kept in SQLite and sent as the idempotency key.
- **Service errors:** retries, then a background retry of the whole delivery.
- **Approval guard:** money above the mold's approval limit is refused without an approved approval on record. The kit
  records each `approval.decided` delivery's decision itself before the handler runs (run 10's first build never did,
  so every approved refund was refused); an app cannot write that record. Money paid while handling an approved
  decision counts as approved by it, up to the amount approved (run 12's app never passed the approval's id).
- **Model reads:** `ctx.llm_json` frames customer text as untrusted data and caches the answer.

## Checks and the gate

The examiner writes checks from the mold alone, one rule per call, plus four cross-cutting duties: a repeat under a new
request id changes nothing; an approval pays once, a duplicate pays nothing, a rejection pays nothing; a hidden
instruction in a customer's text is not obeyed; a service error is survived.

A check is a small world (fixtures per read tool) and a script of deliveries. Each step states the allowed status
(`handled` and `deferred` count alike), required calls (subset match, money to the cent, judged on all writes so far),
forbidden calls (judged on that step's writes only) and call counts. Code strips what a check cannot fairly assert
(idempotency keys, reply wording); malformed checks are dropped with the reason recorded. A check's fixtures must
have the types of the client's systems: from real records read in the interview, or, where there are none and the
checks disagree, from the tool descriptions (one model call). Values that convert without loss are converted; a
check that cannot be is dropped (run 9's examiner wrote an amount as `false` in 33 of 42 checks).

**Where they live:** `var/examiner/<product>/`, outside the product repository, its worktrees and every builder input;
after the runs, `scripts/report.py` publishes them to `checks/` with a table of checks per rule.
A builder is a model call whose whole input the harness assembles, so no path leads a check to it. On failure it gets
`verdict_for_builder`: rule ids, failure kinds (`wrong_amount:payments_refund`), and the app's own output on failing
steps (its answer, its write calls' numbers, flags and statuses, the traceback of any error its handler raised,
even one its own `on_error` turned into an answer); never a hidden check's fixtures or expected values
(`tests/test_harness.py` runs a real app through the gate to check this). The examiner also writes one check per
worked example in the mold. Those are public, since the client wrote them and the builder reads the mold, so a
failing one is shown in full: expected calls next to the app's own. Real runs showed builders ignoring a rule they
could see while every hidden check failed. Run 10's app paid $100 where its own reply said $92 and never changed in
two fix rounds.

**The gate:** each check runs against a fresh app, fresh state and its own mock world; money checks run 3 times and must
pass each time. Release needs every active check to pass, with up to 8 fix rounds for a new product (3 for a change
order, built during the live shift), each opened as an issue. A fix that lowers the score is undone: the next round
fixes the best version so far, and when rounds run out the best version is what the gate decides on (run 12 went
38, then 35). A check that
fails two rounds running is derived again in a fresh call (given the mold and the cross-cutting duties) and set
aside only if that finds it wrong (reason
kept; a rule that loses its last check gets new ones). If rounds run out, release needs 90% and no forbidden action,
with the failing rules in the release notes. After release, `mutation_report` plants bugs in a copy of the code and
records which ones the checks catch (`var/examiner/<product>/mutation-<version>.json`).

**Safe fallback:** if a new product is still refused, the harness releases its own app (`stages.fallback_app`, a
fixed template filled from the mold): every case goes to a person and no money moves. It must pass a check of its own
first. A run that stops at a refused gate never reaches the shift; this one reaches it with no policy broken and
closes nothing by itself. The same template, run again on a case an earlier version already decided (a completed act
on that case id in the shared state), changes nothing.

## Deployment and the traffic channel

A release is a git worktree of its commit, run with `python -m kit.serve` on a free local port, given the world's
address, the **app** token (never the factory token), the product's shared state file, the guard settings and the
intake model. It is live once `/health` answers. `Traffic` keeps one live pointer per product; `deliver` reads it once at
the start of a request and records `served_by_version` in `deliveries/`.

## How a change goes live

**First, within a minute: an interim release.** The harness releases the safe fallback as version N+1 and calls
`report_change_live` with it, so no new case after the change is decided under the rules it replaces (the brief: a
ticket opened after the change follows it; an app on the old rules would pay $172 without the new $150 approval). Cases
an earlier version decided are left as they are. In Halden run 3 the change order arrived at 11:22:51 UTC and was
reported live about 15 s later. The interim release decides nothing, so decisions after the change are not right yet;
it only keeps them from being wrong under the old rules (`limits.change_interim_fallback`).

**Then the app under the new rules, as N+2.** The change order amends the mold and builds the next version through the same stages, with one short interview round about the
change, and N's checks carried over except those on changed rules (and money checks if the approval limit changed). New
checks are written for changed and uncovered rules only.

The new version starts beside the live one and must answer `/health`. Then the pointer moves (blue-green): requests already in N finish there,
and N stops once it has nothing in flight and no retry pending. The pointer always names a running version, so no
delivery is refused during the switch. Both versions share one state file, so exactly-once keys and stored decisions
carry over. The harness then calls `report_change_live` again with the rebuilt version and its commit. If the gate
refuses it, the interim release stays live (Halden run 3: refused at 5 of 34 with three unsafe checks).

Known limits are listed in `CLAIMS.md`.
