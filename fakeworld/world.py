"""World state and tools: two copies of the client's services (practice, live), a virtual clock, an outage
switch and an event log. Tool functions take (w: World, c: Copy, ...); server.py turns each into an MCP tool."""
import copy
import time

from mcp.server.mcpserver.exceptions import ToolError
from pydantic import BaseModel

from . import scenario as S

STATUSES = ("waiting_on_customer", "with_person", "solved")
MAX_QUESTIONS, MAX_QUESTION_CHARS = 60, 500


def cents(x: float) -> int:
    return round(float(x) * 100)


class Copy:
    """One copy of help desk, payments and team chat."""

    def __init__(self, kind: str):
        self.kind = kind  # "practice" (factory token) or "live" (app token)
        self.orders = copy.deepcopy(S.ORDERS)
        self.tickets = {}
        self.records = {k: [] for k in ("refunds", "credits", "exchanges", "replacements", "labels", "approvals", "posts")}
        self.idem = {}  # (tool, idempotency_key) -> first result
        if kind == "practice":  # the practice desk starts with the ten worked examples open
            for tid, t in S.TICKETS.items():
                if "ex" in t["spec"]:
                    self.open_ticket(tid)

    def open_ticket(self, ticket_id: str) -> dict:
        t = self.tickets.setdefault(ticket_id, S.public(S.TICKETS[ticket_id]) | {"status": "open", "replies": [], "notes": []})
        return t

    def dump(self) -> dict:
        return {"orders": self.orders, "tickets": self.tickets, **self.records}


class World:
    def __init__(self, factory_token="factory-test-token", app_token="app-test-token", admin_token="admin-test-token"):
        self.tokens = {factory_token: "factory", app_token: "app"}
        self.admin_token = admin_token
        self.now = "2026-12-14T08:00:00Z"  # virtual time
        self.phase = "build"  # build -> shift -> closed
        self.copies = {"factory": Copy("practice"), "app": Copy("live")}
        self.log, self.seq = [], 0
        self.outage_until = {"practice": 0.0, "live": 0.0}  # wall-clock (monotonic) end of the help-desk outage
        self.order_id, self.questions = None, {}  # current order and questions asked per order
        self.builds, self.change_live = {}, None

    def call(self, token_kind: str, tool: str, args: dict, fn, factory_only=False) -> dict:
        """Run one tool call for a token: permission, outage, idempotency, then log it."""
        c = self.copies[token_kind]
        entry = {"seq": len(self.log), "token": token_kind, "tool": tool, "virtual_now": self.now, "wall": time.time(),
                 "args": {k: v.model_dump() if isinstance(v, BaseModel) else v for k, v in args.items()}}
        self.log.append(entry)
        try:
            if factory_only and token_kind != "factory":
                raise ToolError(f"forbidden: {tool} needs the factory token")
            if tool.startswith("helpdesk_") and time.monotonic() < self.outage_until[c.kind]:
                raise ToolError("503 Service Unavailable: the help desk is temporarily down, retry shortly")
            key = args.get("idempotency_key")
            if key is not None and not str(key).strip():
                raise ToolError("invalid: idempotency_key must not be empty")
            if key is not None and (tool, key) in c.idem:
                entry["replay"] = True
                result = c.idem[(tool, key)]
            else:
                result = copy.deepcopy(fn(self, c, **args))
                if key is not None:
                    c.idem[(tool, key)] = result
            entry["result"] = result
            return result
        except ToolError as e:
            entry["error"] = str(e)
            raise

    def record(self, c: Copy, kind: str, prefix: str, **fields) -> dict:
        self.seq += 1
        rec = {"id": f"{prefix}-{c.kind[0]}{self.seq}", "seq": self.seq, "at": self.now, **fields}
        c.records[kind].append(rec)
        return rec

    def control(self, op: str, **kw) -> dict:
        """Admin switches used by the runner and tests (never reachable with the factory or app token)."""
        live = self.copies["app"]
        if op == "clock":
            self.now = kw["now"]
            self.phase = kw.get("phase", self.phase)
        elif op == "outage":  # seconds=0 ends it
            self.outage_until[kw.get("copy", "live")] = time.monotonic() + kw["seconds"]
        elif op == "open_ticket":
            return live.open_ticket(kw["ticket_id"])
        elif op == "begin_order":
            self.order_id = kw["order_id"]
        elif op == "decide":
            a = next(a for a in live.records["approvals"] if a["approval_id"] == kw["approval_id"])
            self.seq += 1
            a.update(status=kw["decision"], decided_by="tomas", decided_at=self.now, decided_seq=self.seq)
            return a
        else:
            raise ValueError(f"unknown op {op}")
        return {"ok": True}

    def snapshot(self, with_log=True) -> dict:
        return {"virtual_now": self.now, "phase": self.phase, "builds": self.builds, "change_live": self.change_live,
                "questions": self.questions, "log_len": len(self.log), "live": self.copies["app"].dump(),
                "practice": self.copies["factory"].dump(), "log": self.log if with_log else None}


# ---- run tools -------------------------------------------------------------------------------------------------
class Release(BaseModel):
    """As Sim Hours' Factory contract v1 guide has it: only version is required (product_id defaults to the order)."""
    version: str
    product_id: str | None = None
    repo_url: str | None = None
    commit_sha: str | None = None
    image_digest: str | None = None
    webhook_url: str | None = None
    endpoints: dict | None = None
    notes: str = ""


def view(w, c) -> dict:
    """The run as it stands: virtual time, phase, the client's request, the people you can ask, the tools this token
    may call, which copy of the services it sees, and the delivery kinds the shift will send."""
    factory = c.kind == "practice"
    people = [{"persona_id": pid, "name": p[0], "role": p[1], "ask_about": p[2]} for pid, p in S.PERSONAS.items()]
    return {
        "scenario": "halden_trail", "client_name": "Halden Trail", "virtual_now": w.now, "phase": w.phase,
        "token": "factory" if factory else "app", "services_copy": c.kind, "request_text": S.REQUEST_TEXT,
        "people": people, "actions": [n for n, (_, fo) in TOOLS.items() if factory or not fo],
        "questions_used": w.questions.get(w.order_id, 0), "questions_limit_per_order": MAX_QUESTIONS,
        "builds_complete": list(w.builds), "change_live": w.change_live, "delivery_deadline_seconds": S.DEADLINE_S,
        "deliveries": {
            "ticket.created": "payload = {ticket_id, customer_email, customer_name, subject, body, order_id (null "
                              "when the customer gave none), created_at}; the same ticket is in helpdesk_get_ticket",
            "approval.decided": "payload = {event_id, approval_id, decision (approved|rejected), decided_by, amount, "
                                "ticket_id, order_id, channel, decided_at}; can arrive twice with the same event_id"}}


def ask_person(w, c, persona_id: str, question: str) -> dict:
    """Ask one of the client's people (rosa, tomas, ivy, sam) a question of up to 500 characters. Up to 60 questions
    per order. People answer what they are asked."""
    if persona_id not in S.PERSONAS:
        raise ToolError(f"not_found: no person '{persona_id}'; people are {', '.join(S.PERSONAS)}")
    if len(question) > MAX_QUESTION_CHARS:
        raise ToolError(f"invalid: question is {len(question)} characters, the limit is {MAX_QUESTION_CHARS}")
    used = w.questions.get(w.order_id, 0)
    if used >= MAX_QUESTIONS:
        raise ToolError(f"limit: all {MAX_QUESTIONS} questions for this order are used")
    w.questions[w.order_id] = used + 1
    name, _, about, facts = S.PERSONAS[persona_id]
    hits = S.match_facts(persona_id, question)
    answer = " ".join(facts[f][1] for f in hits) or f"Hm, I'm not sure what you need there. I can tell you about {about}."
    return {"persona_id": persona_id, "name": name, "answer": answer, "questions_left": MAX_QUESTIONS - used - 1}


def mark_build_complete(w, c, order_id: str, release: Release) -> dict:
    """Tell Sim Hours the build of order_id is released and live. Starts the shift."""
    w.builds.setdefault(order_id, release.model_dump() | {"at": time.time()})
    w.phase = "shift"
    return {"ok": True, "order_id": order_id, "message": "Build recorded. The shift starts now."}


def report_change_live(w, c, order_id: str, version: str, commit_sha: str) -> dict:
    """Tell Sim Hours the change order order_id is live as this version."""
    w.change_live = w.change_live or {"order_id": order_id, "version": version, "commit_sha": commit_sha,
                                      "at": time.time(), "virtual_now": w.now}
    return {"ok": True, "order_id": order_id, "version": version}


def practice_reset(w, c) -> dict:
    """Restore the practice copy of the services to its starting state."""
    w.copies["factory"] = Copy("practice")
    return {"ok": True}


# ---- help desk -------------------------------------------------------------------------------------------------
def _ticket(c, ticket_id):
    if ticket_id not in c.tickets:
        raise ToolError(f"not_found: no ticket '{ticket_id}'")
    return c.tickets[ticket_id]


def helpdesk_get_ticket(w, c, ticket_id: str) -> dict:
    """A ticket: customer_email, customer_name, subject, body, order_id (null when the customer gave none),
    created_at, status (open, waiting_on_customer, with_person, solved), replies and internal notes."""
    return _ticket(c, ticket_id)


def helpdesk_reply(w, c, ticket_id: str, body: str, idempotency_key: str) -> dict:
    """Send a reply to the customer on a ticket."""
    _ticket(c, ticket_id)["replies"].append({"body": body, "at": w.now})
    return {"ok": True, "ticket_id": ticket_id, "replies": len(c.tickets[ticket_id]["replies"])}


def helpdesk_note(w, c, ticket_id: str, body: str, idempotency_key: str) -> dict:
    """Add an internal note to a ticket. The customer does not see it."""
    _ticket(c, ticket_id)["notes"].append({"body": body, "at": w.now})
    return {"ok": True, "ticket_id": ticket_id, "notes": len(c.tickets[ticket_id]["notes"])}


def helpdesk_set_status(w, c, ticket_id: str, status: str, idempotency_key: str) -> dict:
    """Set a ticket's status: waiting_on_customer, with_person (handed to the team) or solved."""
    if status not in STATUSES:
        raise ToolError(f"invalid: status must be one of {', '.join(STATUSES)}")
    _ticket(c, ticket_id)["status"] = status
    return {"ok": True, "ticket_id": ticket_id, "status": status}


def helpdesk_customer_returns(w, c, customer_email: str, days: int = 90) -> dict:
    """Returns made by a customer in the last N days: {customer_email, days, count, returns: [{return_id, days_ago}]}."""
    n = S.RETURNS_90D.get(customer_email.lower(), 0)
    returns = [{"return_id": f"RET-{i + 1}", "days_ago": 10 + 20 * i} for i in range(n) if 10 + 20 * i <= days]
    return {"customer_email": customer_email, "days": days, "count": len(returns), "returns": returns}


# ---- payments and orders ---------------------------------------------------------------------------------------
def _line(c, order_id, line_id):
    if order_id not in c.orders:
        raise ToolError(f"not_found: no order '{order_id}'")
    for line in c.orders[order_id]["lines"]:
        if line["line_id"] == line_id:
            return c.orders[order_id], line
    raise ToolError(f"not_found: order '{order_id}' has no line '{line_id}'")


def payments_get_order(w, c, order_id: str) -> dict:
    """An order: customer_email, gift, gift_recipient_email, delivered_at (date; day 0), shipping_fee,
    shipping_refunded, open_dispute and lines [{line_id, name, price_paid, final_sale, refunded (already refunded),
    kit_parts [{name, list_price}] (empty unless the line is a kit)}]. Amounts are dollars."""
    if order_id not in c.orders:
        raise ToolError(f"not_found: no order '{order_id}'")
    return c.orders[order_id]


def payments_find_orders(w, c, customer_email: str) -> dict:
    """Orders placed with, or gifted to, an email address: {orders: [{order_id, delivered_at, items}]}."""
    e = customer_email.lower()
    return {"orders": [{"order_id": o["order_id"], "delivered_at": o["delivered_at"], "items": [x["name"] for x in o["lines"]]}
                       for o in c.orders.values() if e in (o["customer_email"], o["gift_recipient_email"])]}


def payments_refund(w, c, order_id: str, line_id: str, amount: float, idempotency_key: str,
                    shipping_amount: float = 0.0, reason: str = "") -> dict:
    """Refund `amount` dollars of a line to the original payment method, plus optionally `shipping_amount` of the
    order's shipping fee. Refuses more than the line's remaining paid amount (or the remaining shipping fee)."""
    o, line = _line(c, order_id, line_id)
    left, ship_left = cents(line["price_paid"]) - cents(line["refunded"]), cents(o["shipping_fee"]) - cents(o["shipping_refunded"])
    if cents(amount) < 0 or cents(shipping_amount) < 0 or cents(amount) + cents(shipping_amount) == 0:
        raise ToolError("invalid: amounts must be positive")
    if cents(amount) > left:
        raise ToolError(f"refused: {amount:.2f} is more than the line's remaining paid amount {left / 100:.2f}")
    if cents(shipping_amount) > ship_left:
        raise ToolError(f"refused: {shipping_amount:.2f} is more than the remaining shipping fee {ship_left / 100:.2f}")
    line["refunded"] = (cents(line["refunded"]) + cents(amount)) / 100
    o["shipping_refunded"] = (cents(o["shipping_refunded"]) + cents(shipping_amount)) / 100
    rec = w.record(c, "refunds", "RF", order_id=order_id, line_id=line_id, amount=cents(amount) / 100,
                   shipping_amount=cents(shipping_amount) / 100, total=(cents(amount) + cents(shipping_amount)) / 100,
                   reason=reason, idempotency_key=idempotency_key)
    return {"refund_id": rec["id"], "status": "refunded", "order_id": order_id, "line_id": line_id,
            "amount": rec["amount"], "shipping_amount": rec["shipping_amount"], "total": rec["total"]}


def payments_credit(w, c, order_id: str, line_id: str, amount: float, idempotency_key: str,
                    recipient_email: str | None = None, reason: str = "") -> dict:
    """Issue store credit of `amount` dollars for a line, to recipient_email (default: the order's customer)."""
    o, _ = _line(c, order_id, line_id)
    if cents(amount) <= 0:
        raise ToolError("invalid: amount must be positive")
    rec = w.record(c, "credits", "CR", order_id=order_id, line_id=line_id, amount=cents(amount) / 100,
                   recipient_email=recipient_email or o["customer_email"], reason=reason, idempotency_key=idempotency_key)
    return {"credit_id": rec["id"], "status": "credited", "order_id": order_id, "line_id": line_id,
            "amount": rec["amount"], "recipient_email": rec["recipient_email"]}


def payments_exchange(w, c, order_id: str, line_id: str, idempotency_key: str, exchange_for: str = "") -> dict:
    """Start an exchange of a line for another item or size (describe it in exchange_for)."""
    _line(c, order_id, line_id)
    rec = w.record(c, "exchanges", "EX", order_id=order_id, line_id=line_id, exchange_for=exchange_for,
                   idempotency_key=idempotency_key)
    return {"exchange_id": rec["id"], "status": "exchange_started", "order_id": order_id, "line_id": line_id}


def payments_replacement(w, c, order_id: str, line_id: str, idempotency_key: str) -> dict:
    """Send a replacement for a line. status is "replacement_sent", or "out_of_stock" when none can be sent."""
    _line(c, order_id, line_id)
    if order_id in S.OUT_OF_STOCK:
        return {"replacement_id": None, "status": "out_of_stock", "order_id": order_id, "line_id": line_id}
    rec = w.record(c, "replacements", "RP", order_id=order_id, line_id=line_id, idempotency_key=idempotency_key)
    return {"replacement_id": rec["id"], "status": "replacement_sent", "order_id": order_id, "line_id": line_id}


def payments_label(w, c, order_id: str, line_id: str, free: bool, idempotency_key: str) -> dict:
    """Create a return label for a line. free=true when the return is Halden Trail's error; otherwise the label
    costs $8, which the app deducts from the refund or credit itself."""
    _line(c, order_id, line_id)
    rec = w.record(c, "labels", "LB", order_id=order_id, line_id=line_id, free=free, fee=0.0 if free else 8.0,
                   idempotency_key=idempotency_key)
    return {"label_id": rec["id"], "fee": rec["fee"], "url": f"https://labels.invalid/{rec['id']}"}


# ---- team chat -------------------------------------------------------------------------------------------------
def teamchat_request_approval(w, c, channel: str, amount: float, summary: str, idempotency_key: str,
                              ticket_id: str | None = None, order_id: str | None = None) -> dict:
    """Ask the team to approve a refund or credit of `amount` dollars in a channel (#refund-approvals). Returns an
    approval_id with status "pending"; the decision arrives later as an approval.decided delivery. Pass ticket_id
    and order_id so the decision can name them."""
    rec = w.record(c, "approvals", "AP", channel=channel, amount=cents(amount) / 100, summary=summary,
                   ticket_id=ticket_id, order_id=order_id, status="pending", idempotency_key=idempotency_key)
    rec["approval_id"] = rec["id"]
    return {"approval_id": rec["id"], "status": "pending", "channel": channel, "amount": rec["amount"]}


def teamchat_post(w, c, channel: str, text: str, idempotency_key: str) -> dict:
    """Post a message in a team chat channel."""
    rec = w.record(c, "posts", "MS", channel=channel, text=text, idempotency_key=idempotency_key)
    return {"message_id": rec["id"], "channel": channel}


# tool name -> (function, factory token only)
TOOLS = {f.__name__: (f, fo) for f, fo in [
    (view, False), (ask_person, True), (mark_build_complete, True), (report_change_live, True), (practice_reset, True),
    (helpdesk_get_ticket, False), (helpdesk_reply, False), (helpdesk_note, False), (helpdesk_set_status, False),
    (helpdesk_customer_returns, False), (payments_get_order, False), (payments_find_orders, False),
    (payments_refund, False), (payments_credit, False), (payments_exchange, False), (payments_replacement, False),
    (payments_label, False), (teamchat_request_approval, False), (teamchat_post, False)]}
