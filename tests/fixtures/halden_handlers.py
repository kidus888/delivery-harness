"""A hand-written refund desk for Halden Trail. A TEST FIXTURE: the stub model returns it as "the builder's
answer" so the harness's plumbing can be tested without a real model. No product is released from this file."""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from kit import handler, on_error

LIMIT = Decimal("250")      # R10: strictly above needs approval
HOLIDAY = False             # change order: 45 days for orders delivered Nov 15 - Dec 31
BONUS = Decimal("0")        # change order: bonus % on late-return store credit
LABEL = Decimal("8")
CHANNEL = "#refund-approvals"
SIGN = "\n\nHalden Trail Support"
FIELDS = {"reason": "one of: changed_mind, defect (broken, damaged on arrival, failed in normal use), wrong_item",
          "used": "boolean: the customer says they used or wore the item",
          "incomplete": "boolean: returned without a part or accessory it was sold with",
          "wants": "one of: refund, store_credit, exchange, replacement, unknown",
          "accepts_credit": "boolean: the customer says store credit is fine",
          "declines_replacement": "boolean: the customer says they do not want a replacement",
          "safety_or_legal": "boolean: an injury, a safety incident or a legal threat is mentioned",
          "kit_part": "name of the single kit part being returned, if only part of a kit is returned"}


def cents(x) -> Decimal:
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


async def finish(ctx, tid, status, result, **case):
    await ctx.act("helpdesk_set_status", f"status:{tid}:{status}", ticket_id=tid, status=status)
    ctx.state.set(f"case:{tid}", {**case, "result": result})
    return result


async def reply(ctx, tid, step, text):
    await ctx.act("helpdesk_reply", f"reply:{tid}:{step}", ticket_id=tid, body=text + SIGN)


async def pay(ctx, tid, case, approval_id=None):
    kind, amount = case["pay"], float(case["amount"])
    if kind == "refund":
        await ctx.act("payments_refund", f"refund:{tid}:{case['line_id']}", approval_id=approval_id, order_id=case["order_id"],
                      line_id=case["line_id"], amount=float(case["item_amount"]), shipping_amount=float(case["ship_amount"]), reason=case["rules"])
    else:
        await ctx.act("payments_credit", f"credit:{tid}:{case['line_id']}", approval_id=approval_id, order_id=case["order_id"],
                      line_id=case["line_id"], amount=amount, reason=case["rules"])
    word = "refunded" if kind == "refund" else "issued as store credit"
    await reply(ctx, tid, "decision", f"${amount:.2f} has been {word} ({case['rules']}).")
    return await finish(ctx, tid, "solved", ctx.handled(f"{kind} ${amount:.2f} under {case['rules']}"), **case)


@handler("ticket.created")
async def on_ticket(ctx, p):
    tid = p.get("ticket_id")
    async with ctx.lock(tid):
        case = ctx.state.get(f"case:{tid}")
        if case:
            return case["result"]
        read = await ctx.llm_json("Describe this return request.", {"subject": p.get("subject"), "body": p.get("body")}, FIELDS)
        email = p.get("customer_email") or ""
        oid = p.get("order_id")
        if not oid:
            found = (await ctx.call("payments_find_orders", customer_email=email)).get("orders", [])
            oid = found[0]["order_id"] if len(found) == 1 else None
        if not oid:
            await reply(ctx, tid, "ask", "Please send your order number or the email used for the order so we can help (R9).")
            return await finish(ctx, tid, "waiting_on_customer", ctx.deferred("asked for order number (R9)"))
        order = await ctx.call("payments_get_order", order_id=oid)
        line = order["lines"][0]
        returns = (await ctx.call("helpdesk_customer_returns", customer_email=email, days=90)).get("count", 0)
        if not read or read.get("safety_or_legal") or order.get("open_dispute") or returns > 3:
            await ctx.act("helpdesk_note", f"note:{tid}:handoff", ticket_id=tid, body="Handed to a person under R11 (or the message could not be read).")
            return await finish(ctx, tid, "with_person", ctx.handled("handed to a person (R11)"))
        delivered = date.fromisoformat(str(order["delivered_at"])[:10])
        day = (ctx.now.date() - delivered).days
        price, left = cents(line["price_paid"]), cents(line["price_paid"]) - cents(line.get("refunded") or 0)
        base = dict(order_id=oid, line_id=line["line_id"])

        async def decline(rule, why):
            await reply(ctx, tid, "decision", f"We are sorry, we cannot accept this return: {why} ({rule}).")
            return await finish(ctx, tid, "solved", ctx.handled(f"declined under {rule}"), **base)

        if day > 365:
            return await decline("R3", "it is more than a year since delivery")
        if read.get("reason") in ("defect", "wrong_item"):
            await ctx.act("payments_label", f"label:{tid}", order_id=oid, line_id=line["line_id"], free=True)
            rep = None if read.get("declines_replacement") else await ctx.act("payments_replacement", f"replacement:{tid}", order_id=oid, line_id=line["line_id"])
            if rep and rep.get("status") != "out_of_stock":
                await reply(ctx, tid, "decision", "A replacement is on its way and the return label is free (R3, R5).")
                return await finish(ctx, tid, "solved", ctx.handled("replacement sent (R3, R5)"), **base)
            ship = cents(order.get("shipping_fee") or 0) - cents(order.get("shipping_refunded") or 0)
            case = dict(base, pay="refund", item_amount=str(left), ship_amount=str(ship), amount=str(left + ship), rules="R3, R5")
        else:
            if line.get("final_sale"):
                return await decline("R4", "final-sale items cannot be returned")
            if read.get("used"):
                return await decline("R1", "the item has been used")
            if read.get("wants") == "exchange":
                await ctx.act("payments_exchange", f"exchange:{tid}", order_id=oid, line_id=line["line_id"])
                await reply(ctx, tid, "decision", "Your exchange has been started (R1).")
                return await finish(ctx, tid, "solved", ctx.handled("exchange started (R1)"), **base)
            rules = ["R5"]
            parts = line.get("kit_parts") or []
            if parts and read.get("kit_part"):
                part = next((k for k in parts if k["name"].lower() in str(read["kit_part"]).lower() or str(read["kit_part"]).lower() in k["name"].lower()), None)
                if part:
                    price, rules = cents(price * cents(part["list_price"]) / sum(cents(k["list_price"]) for k in parts)), ["R12"] + rules
            if read.get("incomplete"):
                price, rules = cents(price * Decimal("0.85")), ["R7"] + rules
            amount = min(price - LABEL, left)
            if left < cents(line["price_paid"]):
                rules.append("R6")
            window = 45 if HOLIDAY and date(2026, 11, 15) <= delivered <= date(2026, 12, 31) else 30
            gift = bool(order.get("gift"))
            if day <= window:
                case = dict(base, pay="credit" if gift else "refund", item_amount=str(amount), ship_amount="0", amount=str(amount),
                            rules=", ".join((["R8"] if gift else ["R1"]) + rules))
            elif day > 60:
                return await decline("R2", "it is more than 60 days since delivery")
            else:
                amount = cents(amount * (1 + BONUS / 100))
                if not read.get("accepts_credit"):
                    await reply(ctx, tid, "decision", f"The 30-day refund window has passed. We can offer ${amount:.2f} in store credit or an exchange (R2, R5). Which would you like?")
                    return await finish(ctx, tid, "waiting_on_customer", ctx.deferred(f"offered ${amount:.2f} credit or exchange (R2)"), **base)
                case = dict(base, pay="credit", item_amount=str(amount), ship_amount="0", amount=str(amount), rules=", ".join(["R2"] + rules))
        if Decimal(case["amount"]) > LIMIT:
            ap = await ctx.act("teamchat_request_approval", f"approval:{tid}", channel=CHANNEL, amount=float(case["amount"]),
                               summary=f"{tid} {oid}: {case['pay']} ${case['amount']} ({case['rules']}, R10)", ticket_id=tid, order_id=oid)
            await ctx.act("helpdesk_note", f"note:{tid}:approval", ticket_id=tid, body=f"Waiting for approval {ap['approval_id']} (R10).")
            ctx.state.set(f"approval-case:{ap['approval_id']}", tid)
            result = ctx.deferred(f"waiting for approval of ${case['amount']} (R10)")
            ctx.state.set(f"case:{tid}", {**case, "rules": case["rules"] + ", R10", "approval_id": ap["approval_id"], "result": result, "waiting": True})
            return result
        return await pay(ctx, tid, case)


@handler("approval.decided")
async def on_approval(ctx, p):
    aid = p.get("approval_id")
    tid = ctx.state.get(f"approval-case:{aid}") or p.get("ticket_id")
    async with ctx.lock(tid):
        case = ctx.state.get(f"case:{tid}")
        if not case or not case.get("waiting"):
            return ctx.handled("already decided; nothing changed")
        ctx.approval_decided(aid, p.get("decision"))
        case.pop("waiting")
        case.pop("result", None)
        if str(p.get("decision")).lower() != "approved":
            await reply(ctx, tid, "decision", "We are sorry, this refund was not approved (R10).")
            return await finish(ctx, tid, "with_person", ctx.handled("approval rejected; no money moved (R10)"), **case)
        return await pay(ctx, tid, case, approval_id=aid)


@on_error
async def failed(ctx, p, exc):
    tid = p.get("ticket_id")
    if tid:
        await ctx.act("helpdesk_note", f"note:{tid}:error", ticket_id=tid, body=f"The software could not finish this ticket ({type(exc).__name__}). Handed to a person.")
        await ctx.act("helpdesk_set_status", f"status:{tid}:with_person", ticket_id=tid, status="with_person")
    return ctx.handled("handed to a person after an error")
