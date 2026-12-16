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
- `await ctx.call(tool, **args)`: a READ on the client's services. Service errors are retried for you.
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
