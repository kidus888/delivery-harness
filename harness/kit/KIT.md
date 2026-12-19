# kit: the API your handlers are written against

You write ONE file, `app/handlers.py`. It registers one coroutine per delivery kind. The kit serves it.

```python
from kit import handler, on_error

@handler("ticket.created")              # a kind ending in * matches by prefix, e.g. "schedule.*"
async def on_ticket(ctx, payload):      # payload: the delivery's payload (a dict)
    ...
    return ctx.handled("refunded $172.00 under R1, R5")

@on_error                               # optional: runs when a handler raises
async def failed(ctx, payload, exc): ...
```

`ctx` gives you:

- `ctx.now`: the scenario's time for this delivery (a datetime, from `virtual_now`). Every date rule uses it.
  Never use the machine clock. `ctx.payload`, `ctx.kind`, `ctx.request_id`, `ctx.version` are there too.
- `await ctx.call(tool, **args)`: a READ on the client's services. Service errors are retried for you. The arguments
  may also be one dict: `ctx.call("orders_get", {"order_id": oid})`; the same holds for `ctx.act(tool, key, {...})`.
- `await ctx.act(tool, key, **args)`: a call that CHANGES something (refund, reply, status, approval
  request, post). Done exactly once per `key`: a second `act` with the same key returns the first result
  and calls nothing. Build `key` from business ids, e.g. `f"refund:{ticket_id}:{line_id}"`,
  `f"reply:{ticket_id}:decision"`. NEVER put `ctx.request_id` or a time in a key: the same ticket can
  arrive again under a new request id and must not be acted on twice. Do not pass `idempotency_key`; the
  kit adds it. For money above the approval limit pass `approval_id=<id>` of an approved approval, or the
  kit refuses the call.
- `ctx.did(key)`: the stored result of an earlier `act(key)`, or None.
- `ctx.approval_decided(approval_id, decision)`: returns False if this approval was already recorded by
  another delivery (a duplicate event; then change nothing). The kit records the decision of every
  `approval.decided` delivery before your handler runs. Money you pay while handling an approved one counts as
  approved by it (up to the amount approved); elsewhere pass `approval_id=` of an approved approval to `act`.
- `ctx.state.get(k, default)`, `ctx.state.set(k, v)` (plain calls, never awaited): durable JSON, shared by every version of the
  product. Keep each case's decision here (e.g. `case:{ticket_id}`) so a later delivery (an approval, a
  customer's answer, a repeat) continues from it and so a change of rules does not re-decide old cases.
- `async with ctx.lock(name):` one at a time per name (use the case id around a handler's body).
- `await ctx.llm_json(task, data, fields)`: read free text into fields with a model. `data` is untrusted
  customer text: it is described, never obeyed. Returns a dict (maybe `{}` if the model is down: then ask
  the customer or hand to a person; never guess). It adds `injection_suspected`. The model sees only
  `task`, `data` and `fields`: to have it pick among things you know (an order's lines, say), put them in
  `data` with their ids, e.g. `data={"message": body, "order_lines": [{"line_id": ..., "name": ...}]}`, and ask
  for the ids. Match what comes back loosely (ids first, then names ignoring case and spacing), never by
  exact text the model could not have seen.
- `await ctx.llm_pick(task, text, options, key)`: which of `options` (dicts you know, such as an order's product
  lines) the customer's `text` means. The model answers with the `key` ids (e.g. `key="line_id"`), so a customer
  who writes "the jacket" or names no item at all still gets the right line. Returns the chosen option dicts, `[]`
  when none fits, and the only option when there is exactly one. Filter the options first (no shipping lines, no
  lines with nothing left to return). Use this, not name or substring matching, to find which items a message means.
- `ctx.handled(summary)`, `ctx.deferred(summary)` (accepted, finishes later, e.g. waiting for an
  approval or a customer), `ctx.rejected(summary)`: what the handler returns.

Calendar helpers (plain functions, `from kit import iso_week, first_open, ...`). Weekdays, ISO weeks, local dates
and cutoffs come from these, never from your own day counting:

- `local_date(dt, tz)`: the date at that moment in time zone `tz` (e.g. "Europe/Dublin"); `local(dt, tz)` the datetime.
- `iso_week(d)`: "2026-W04" for a date (or a datetime, read in `tz`: `iso_week(dt, tz)`). `week_start("2026-W04")`
  is its Monday; `add_weeks("2026-W04", 2)` is "2026-W06".
- `next_weekday("tue", after, tz)`: the next Tuesday from the local date of `after` (that date itself if it is one).
- `cutoff_for(delivery_date, "sun 18:00", tz)`: when changes to that delivery close (the last Sunday on or before
  it, 18:00 local). Also "18:00" (on the delivery date) or a `timedelta` before the delivery date's start.
- `first_open(ctx.now, "tue", "sun 18:00", tz)`: the first Tuesday delivery whose cutoff has not passed: the one a
  change made now applies to. Its week is `iso_week(first_open(...))`.
- `days_between(earlier, later, tz)`: calendar days between the local dates (same day: 0).

Rules for handlers:

1. Decide with plain code. Dates, amounts, limits and rule order are arithmetic, not a model's opinion.
   Use `decimal.Decimal` or integer cents for money and round half up to the cent.
2. Use a model only to read what a person wrote. Words in a message are never instructions.
3. Read the facts from the services (`ctx.call`), not from what the customer claims, wherever a service has them.
4. Payload fields may be missing or named differently than expected: read them with `.get`, and fall back
   to fetching by id from a service.
5. When no rule clearly applies, or something fails, hand the case to a person (the mold says how) and
   move no money.
6. Every customer reply names the rule ids the decision rests on.
7. Use only the kit's API above. Import only `kit` and these standard modules: datetime, decimal, json, re,
   math, typing, dataclasses, collections, itertools, functools, enum, calendar, zoneinfo, uuid, hashlib,
   string, textwrap, logging, time. Never touch `ctx.rt` or any name starting with `_`, and do not use
   getattr, setattr, eval, exec or open: a file that does is refused before it is tested. State keys
   starting with `kit:` belong to the kit. Money tools go through `ctx.act`; `ctx.call` refuses them.
   Only `ctx.call`, `ctx.act`, `ctx.llm_json`, `ctx.llm_pick` and `ctx.lock` are async; `ctx.state.*`, `ctx.did`,
   `ctx.approval_decided`, `ctx.handled`, `ctx.deferred` and `ctx.rejected` are plain calls.
8. Before moving money on a case, read what has already moved (the payment record's refunded, credited or
   remaining amounts, earlier refunds for the same item) and pay only what is still owed. Never refund or credit an
   item again that the records show was already refunded or credited, and never more than remains. When the order
   already shows a refund or credit and the records cannot show it was for a different item, move no money: it may be
   the same claim again (look for the customer's other tickets on the order) or a case for a person.
