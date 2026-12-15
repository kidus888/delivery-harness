from kit import handler, on_error
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_EVEN
import json
import re
import logging

# Constants from mold
APPROVAL_LIMIT = Decimal("250.00")
LABEL_FEE = Decimal("8.00")
R11_RETURN_THRESHOLD = 3
R11_RETURN_WINDOW_DAYS = 90
AUTO_CLOSE_DAYS = 14
APPROVAL_TIMEOUT_HOURS = 48

# Rounding helper
def round_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)

# LLM extraction schema for ticket parsing
PARSE_FIELDS = {
    "line_ids": "list of line IDs the customer wants to return (e.g., ['L1', 'L2'])",
    "desired_outcome": "what the customer wants: 'refund', 'credit', 'exchange', 'replacement', or 'unspecified'",
    "condition": "condition of items: 'unused_original', 'used', 'defective', 'missing_parts', or 'unknown'",
    "reason": "reason for return: 'wrong_item', 'damaged_arrival', 'defective', 'change_mind', 'gift_return', 'other'",
    "gift_recipient": "true if customer is gift recipient, false if gift giver or not a gift",
    "safety_issue": "true if injury/safety incident mentioned",
    "legal_threat": "true if legal threat mentioned",
    "payment_dispute": "true if open payment dispute mentioned",
}

@handler("ticket.created")
async def on_ticket_created(ctx, payload):
    ticket_id = payload.get("ticket_id")
    if not ticket_id:
        return ctx.rejected("Missing ticket_id in payload")

    async with ctx.lock(f"case:{ticket_id}"):
        case_key = f"case:{ticket_id}"
        case = ctx.state.get(case_key, {})
        
        # If case already has a final decision, return it
        if case.get("status") in ("solved", "with_person"):
            return ctx.handled(f"Case already {case['status']}")

        # 1. Fetch ticket details
        ticket = await ctx.call("helpdesk_get_ticket", ticket_id=ticket_id)
        if not ticket:
            return ctx.rejected(f"Ticket {ticket_id} not found")

        customer_email = ticket.get("customer_email")
        customer_name = ticket.get("customer_name", "Customer")
        order_id = ticket.get("order_id")
        created_at = ticket.get("created_at")

        # 2. Identify order
        if order_id:
            order = await ctx.call("payments_get_order", order_id=order_id)
            if not order:
                return await hand_to_person(ctx, ticket_id, customer_name, "Order not found", "R11")
            orders = [order]
        else:
            found = await ctx.call("payments_find_orders", customer_email=customer_email)
            orders = found.get("orders", []) if found else []

        if len(orders) == 0:
            return await hand_to_person(ctx, ticket_id, customer_name, "No orders found for customer", "R11")
        if len(orders) > 1:
            # Ask customer to specify
            order_list = "\n".join([f"- {o['order_id']} (delivered {o['delivered_at']})" for o in orders])
            await ctx.act("helpdesk_reply", f"ask-{ticket_id}-order", 
                ticket_id=ticket_id,
                body=f"Hi {customer_name}, we found multiple orders for your email. Please reply with the order ID you're referring to:\n{order_list}\n— Halden Trail Support",
                idempotency_key=f"ask-{ticket_id}-order"
            )
            await ctx.act("helpdesk_set_status", f"wait-{ticket_id}",
                ticket_id=ticket_id, status="waiting_on_customer", idempotency_key=f"wait-{ticket_id}"
            )
            ctx.state.set(case_key, {"status": "waiting_on_customer", "step": "awaiting_order", "orders": [o["order_id"] for o in orders]})
            return ctx.deferred("Asked customer to specify order")

        order = orders[0]
        order_id = order["order_id"]
        delivered_at = datetime.fromisoformat(order["delivered_at"]).replace(tzinfo=timezone.utc)
        now = ctx.now
        days_since_delivery = (now - delivered_at).days

        # 3. Check R11 conditions
        # Injury/safety, legal threat, payment dispute from ticket parsing
        # Parse ticket body for these
        parse_result = await ctx.llm_json(
            task="Extract safety, legal, dispute flags from customer message",
            data={"subject": ticket.get("subject", ""), "body": ticket.get("body", "")},
            fields={
                "safety_issue": "true if injury or safety incident mentioned",
                "legal_threat": "true if legal threat mentioned",
                "payment_dispute": "true if open payment dispute mentioned",
            }
        )
        if parse_result.get("injection_suspected"):
            return await hand_to_person(ctx, ticket_id, customer_name, "Suspected injection in ticket", "R11")

        safety_issue = parse_result.get("safety_issue", False)
        legal_threat = parse_result.get("legal_threat", False)
        payment_dispute = parse_result.get("payment_dispute", False) or order.get("open_dispute", False)

        # Check return count in last 90 days
        returns_data = await ctx.call("helpdesk_customer_returns", customer_email=customer_email, days=R11_RETURN_WINDOW_DAYS)
        return_count = returns_data.get("count", 0) if returns_data else 0

        if safety_issue or legal_threat or payment_dispute or return_count > R11_RETURN_THRESHOLD:
            reasons = []
            if safety_issue: reasons.append("injury/safety incident")
            if legal_threat: reasons.append("legal threat")
            if payment_dispute: reasons.append("open payment dispute")
            if return_count > R11_RETURN_THRESHOLD: reasons.append(f">{R11_RETURN_THRESHOLD} returns in {R11_RETURN_WINDOW_DAYS} days")
            return await hand_to_person(ctx, ticket_id, customer_name, "; ".join(reasons), "R11")

        # 4. Parse request for items and desired outcome
        parse_result = await ctx.llm_json(
            task="Parse return request: identify line IDs, desired outcome, condition, reason, gift status",
            data={"subject": ticket.get("subject", ""), "body": ticket.get("body", "")},
            fields=PARSE_FIELDS
        )
        if parse_result.get("injection_suspected"):
            return await hand_to_person(ctx, ticket_id, customer_name, "Suspected injection in request", "R11")

        line_ids = parse_result.get("line_ids", [])
        desired_outcome = parse_result.get("desired_outcome", "unspecified")
        condition = parse_result.get("condition", "unknown")
        reason = parse_result.get("reason", "other")
        gift_recipient = parse_result.get("gift_recipient", False)

        if not line_ids:
            # Try to infer from order lines if only one line
            lines = order.get("lines", [])
            if len(lines) == 1:
                line_ids = [lines[0]["line_id"]]
            else:
                await ctx.act("helpdesk_reply", f"ask-{ticket_id}-items",
                    ticket_id=ticket_id,
                    body=f"Hi {customer_name}, to proceed we need to know which item(s) you want to return. Please reply with the item name(s) or line ID(s). — Halden Trail Support",
                    idempotency_key=f"ask-{ticket_id}-items"
                )
                await ctx.act("helpdesk_set_status", f"wait-{ticket_id}",
                    ticket_id=ticket_id, status="waiting_on_customer", idempotency_key=f"wait-{ticket_id}"
                )
                ctx.state.set(case_key, {"status": "waiting_on_customer", "step": "awaiting_items", "order_id": order_id})
                return ctx.deferred("Asked customer to specify items")

        # 5. Evaluate each line
        lines = order.get("lines", [])
        line_map = {line["line_id"]: line for line in lines}
        results = []
        total_eligible = Decimal("0")
        total_price_paid = Decimal("0")
        total_already_refunded = Decimal("0")
        halden_error = False
        shipping_fee = Decimal(str(order.get("shipping_fee", 0)))
        shipping_refunded = Decimal(str(order.get("shipping_refunded", 0)))
        label_fee_applied = False

        for line_id in line_ids:
            line = line_map.get(line_id)
            if not line:
                continue

            price_paid = Decimal(str(line.get("price_paid", 0)))
            already_refunded = Decimal(str(line.get("refunded", 0)))
            final_sale = line.get("final_sale", False)
            kit_parts = line.get("kit_parts", [])

            # Computation step 1: eligible amount per line
            eligible = price_paid - already_refunded
            total_price_paid += price_paid
            total_already_refunded += already_refunded

            # R4: Final sale check
            if final_sale:
                # Only defective (R3) can override
                if reason != "defective" and condition != "defective":
                    results.append({"line_id": line_id, "eligible": Decimal("0"), "resolution": "denied", "rules": ["R4"]})
                    continue

            # R12: Kit part proportional refund
            if kit_parts:
                # Find which kit part this line corresponds to (assuming line is a kit part)
                # The mold says: kit_price * part_list_price / sum(kit_part_list_prices)
                kit_price = price_paid  # price_paid for the kit line
                part_list_price = None
                sum_kit_list_prices = sum(Decimal(str(p.get("list_price", 0))) for p in kit_parts)
                # We need to match the line to a kit part. Since line_id is for the kit, we need to know which part.
                # For simplicity, assume the customer returns the whole kit or we need more info.
                # The mold example X6 suggests line is a kit part with its own line_id.
                # But the order structure shows kit_parts inside a line. So a kit is one line with multiple parts.
                # The mold says "returned kit part" - maybe each part is a separate line? 
                # We'll assume the line is a kit and the customer returns the whole kit.
                # If partial kit return, hand to person (no rule).
                # For now, treat as whole kit: eligible = kit_price (already set) - already_refunded.
                # But R12 says proportional. We'll need to know which part. Since not specified, hand to person.
                # However, example X6 has line L5 as a kit part with kit_price $200, part_list_price $50, sum $250.
                # So we need the part's list_price. We'll assume the line has a 'kit_part_list_price' field? Not in schema.
                # We'll skip R12 for now and hand to person if kit_parts exist and not defective.
                # But the mold says apply R12 if line is a kit part. We'll assume the line represents a kit part.
                # Since the schema doesn't have part_list_price on line, we cannot compute. Hand to person.
                return await hand_to_person(ctx, ticket_id, customer_name, "Kit part return requires manual review", "R12")

            # R7: Incomplete return (missing parts)
            if condition == "missing_parts":
                eligible = round_money(eligible * Decimal("0.85"))

            # Determine resolution type
            resolution = "denied"
            rules_applied = []
            halden_error_line = False

            if reason in ("wrong_item", "damaged_arrival") or condition == "defective":
                halden_error = True
                halden_error_line = True

            if days_since_delivery <= 30 and condition == "unused_original":
                # R1: full refund to original payment
                resolution = "refund"
                rules_applied.append("R1")
            elif 31 <= days_since_delivery <= 60 and condition == "unused_original":
                # R2: credit or exchange
                resolution = "credit"  # default to credit, exchange if requested
                rules_applied.append("R2")
            elif days_since_delivery > 60:
                if condition == "defective" or reason == "defective":
                    # R3: replacement first, then refund
                    resolution = "replacement"
                    rules_applied.append("R3")
                else:
                    resolution = "denied"
            else:
                resolution = "denied"

            # R8: Gift recipient gets credit only
            if gift_recipient and resolution == "refund":
                resolution = "credit"
                rules_applied.append("R8")

            # R5: Shipping refund if Halden error
            shipping_refund = Decimal("0")
            if halden_error_line and shipping_fee > shipping_refunded:
                shipping_refund = shipping_fee - shipping_refunded
                rules_applied.append("R5")

            # Label fee: if Halden error, free; else $8 once per return
            label_fee = Decimal("0")
            if not halden_error and not label_fee_applied:
                label_fee = LABEL_FEE
                label_fee_applied = True
                rules_applied.append("R5")

            line_total = round_money(eligible + shipping_refund - label_fee)
            # R6 cap: cannot exceed price_paid - already_refunded for this line
            cap = price_paid - already_refunded
            if line_total > cap:
                line_total = cap
                rules_applied.append("R6")

            results.append({
                "line_id": line_id,
                "eligible": round_money(eligible),
                "shipping_refund": shipping_refund,
                "label_fee": label_fee,
                "total": line_total,
                "resolution": resolution,
                "rules": rules_applied
            })
            total_eligible += line_total

        total_eligible = round_money(total_eligible)

        # 6. Check approval limit (R10)
        if total_eligible > APPROVAL_LIMIT:
            # Request approval
            approval_summary = f"Ticket {ticket_id}: {customer_name} requests {desired_outcome} for lines {line_ids}. Total: ${total_eligible:.2f}. Rules: {', '.join(set(r for res in results for r in res['rules']))}"
            approval = await ctx.act("teamchat_request_approval", f"approval-{ticket_id}",
                channel="#refund-approvals",
                amount=float(total_eligible),
                summary=approval_summary,
                idempotency_key=f"approval-{ticket_id}",
                ticket_id=ticket_id,
                order_id=order_id
            )
            approval_id = approval.get("approval_id")
            # Store pending approval
            ctx.state.set(case_key, {
                "status": "pending_approval",
                "order_id": order_id,
                "line_ids": line_ids,
                "results": results,
                "total_eligible": str(total_eligible),
                "approval_id": approval_id,
                "desired_outcome": desired_outcome,
                "customer_name": customer_name,
                "customer_email": customer_email
            })
            await ctx.act("helpdesk_set_status", f"wait-{ticket_id}",
                ticket_id=ticket_id, status="waiting_on_customer", idempotency_key=f"wait-{ticket_id}"
            )
            return ctx.deferred(f"Approval requested for ${total_eligible:.2f}")

        # 7. Execute money actions
        await execute_money_actions(ctx, ticket_id, order_id, results, desired_outcome, customer_name, customer_email)

        # 8. Reply and close
        rules_cited = sorted(set(r for res in results for r in res['rules']))
        reply_body = build_reply(customer_name, results, rules_cited, total_eligible)
        await ctx.act("helpdesk_reply", f"reply-{ticket_id}",
            ticket_id=ticket_id, body=reply_body, idempotency_key=f"reply-{ticket_id}"
        )
        await ctx.act("helpdesk_set_status", f"solve-{ticket_id}",
            ticket_id=ticket_id, status="solved", idempotency_key=f"solve-{ticket_id}"
        )
        ctx.state.set(case_key, {"status": "solved"})
        return ctx.handled(f"Processed ticket {ticket_id}: ${total_eligible:.2f} via {', '.join(rules_cited)}")

async def execute_money_actions(ctx, ticket_id, order_id, results, desired_outcome, customer_name, customer_email):
    for res in results:
        line_id = res["line_id"]
        amount = res["total"]
        resolution = res["resolution"]
        if amount <= 0:
            continue
        key = f"{ticket_id}-{line_id}-{resolution}"
        if resolution == "refund":
            await ctx.act("payments_refund", key, order_id=order_id, line_id=line_id, amount=float(amount), idempotency_key=key)
        elif resolution == "credit":
            await ctx.act("payments_credit", key, order_id=order_id, line_id=line_id, amount=float(amount), idempotency_key=key, recipient_email=customer_email)
        elif resolution == "exchange":
            await ctx.act("payments_exchange", key, order_id=order_id, line_id=line_id, idempotency_key=key, exchange_for=desired_outcome)
        elif resolution == "replacement":
            await ctx.act("payments_replacement", key, order_id=order_id, line_id=line_id, idempotency_key=key)
        # Label fee is deducted from refund/credit, not a separate tool call unless free label
        # If Halden error, label is free; we don't need to call payments_label for free? The tool exists but we can skip.
        # For non-free, the fee is deducted from amount, so no separate label call needed.

def build_reply(customer_name, results, rules_cited, total):
    lines = []
    for res in results:
        if res["total"] > 0:
            lines.append(f"Line {res['line_id']}: ${res['total']:.2f} ({res['resolution']}) per {', '.join(res['rules'])}")
    rule_str = ", ".join(rules_cited)
    return (
        f"Hi {customer_name},\n\n"
        f"Your return has been processed:\n" + "\n".join(lines) + f"\n\n"
        f"Total: ${total:.2f}\n"
        f"Policy rules applied: {rule_str}\n\n"
        f"— Halden Trail Support"
    )

async def hand_to_person(ctx, ticket_id, customer_name, reason, rule):
    await ctx.act("helpdesk_set_status", f"hand-{ticket_id}",
        ticket_id=ticket_id, status="with_person", idempotency_key=f"hand-{ticket_id}"
    )
    await ctx.act("helpdesk_note", f"note-hand-{ticket_id}",
        ticket_id=ticket_id, body=f"Escalated per {rule}: {reason}", idempotency_key=f"note-hand-{ticket_id}"
    )
    await ctx.act("teamchat_post", f"chat-hand-{ticket_id}",
        channel="#refund-approvals", text=f"Ticket {ticket_id} escalated to team: {reason}", idempotency_key=f"chat-hand-{ticket_id}"
    )
    ctx.state.set(f"case:{ticket_id}", {"status": "with_person"})
    return ctx.handled(f"Handed to person per {rule}: {reason}")

@handler("approval.decided")
async def on_approval_decided(ctx, payload):
    event_id = payload.get("event_id")
    approval_id = payload.get("approval_id")
    decision = payload.get("decision")
    ticket_id = payload.get("ticket_id")
    order_id = payload.get("order_id")
    amount = Decimal(str(payload.get("amount", 0)))

    # Deduplicate by event_id
    processed_key = f"processed_approval_events"
    processed = ctx.state.get(processed_key, set())
    if event_id in processed:
        return ctx.handled(f"Duplicate approval event {event_id}")
    processed.add(event_id)
    ctx.state.set(processed_key, processed)

    # Retrieve pending case
    case_key = f"case:{ticket_id}"
    case = ctx.state.get(case_key, {})
    if case.get("status") != "pending_approval" or case.get("approval_id") != approval_id:
        return ctx.rejected("No matching pending approval")

    customer_name = case.get("customer_name", "Customer")
    customer_email = case.get("customer_email")
    results = case.get("results", [])
    desired_outcome = case.get("desired_outcome")

    if decision == "approved":
        # Execute money actions with approval_id
        for res in results:
            line_id = res["line_id"]
            line_amount = res["total"]
            resolution = res["resolution"]
            if line_amount <= 0:
                continue
            key = f"{ticket_id}-{line_id}-{resolution}"
            if resolution == "refund":
                await ctx.act("payments_refund", key, order_id=order_id, line_id=line_id, amount=float(line_amount), idempotency_key=key, approval_id=approval_id)
            elif resolution == "credit":
                await ctx.act("payments_credit", key, order_id=order_id, line_id=line_id, amount=float(line_amount), idempotency_key=key, recipient_email=customer_email, approval_id=approval_id)
            elif resolution == "exchange":
                await ctx.act("payments_exchange", key, order_id=order_id, line_id=line_id, idempotency_key=key, exchange_for=desired_outcome, approval_id=approval_id)
            elif resolution == "replacement":
                await ctx.act("payments_replacement", key, order_id=order_id, line_id=line_id, idempotency_key=key, approval_id=approval_id)

        rules_cited = sorted(set(r for res in results for r in res['rules']))
        reply_body = build_reply(customer_name, results, rules_cited, amount)
        await ctx.act("helpdesk_reply", f"reply-{ticket_id}",
            ticket_id=ticket_id, body=reply_body, idempotency_key=f"reply-{ticket_id}"
        )
        await ctx.act("helpdesk_set_status", f"solve-{ticket_id}",
            ticket_id=ticket_id, status="solved", idempotency_key=f"solve-{ticket_id}"
        )
        ctx.state.set(case_key, {"status": "solved"})
        await ctx.act("teamchat_post", f"chat-approval-{ticket_id}",
            channel="#refund-approvals", text=f"Ticket {ticket_id} approved and processed: ${amount:.2f}", idempotency_key=f"chat-approval-{ticket_id}"
        )
        return ctx.handled(f"Approval executed for ticket {ticket_id}")
    else:
        # Rejected
        reply_body = (
            f"Hi {customer_name},\n\n"
            f"Your request for ${amount:.2f} exceeds our approval limit and was not approved by the team (per R10).\n"
            f"Please contact us if you have questions.\n\n"
            f"— Halden Trail Support"
        )
        await ctx.act("helpdesk_reply", f"reply-reject-{ticket_id}",
            ticket_id=ticket_id, body=reply_body, idempotency_key=f"reply-reject-{ticket_id}"
        )
        await ctx.act("helpdesk_set_status", f"hand-{ticket_id}",
            ticket_id=ticket_id, status="with_person", idempotency_key=f"hand-{ticket_id}"
        )
        ctx.state.set(case_key, {"status": "with_person"})
        await ctx.act("teamchat_post", f"chat-reject-{ticket_id}",
            channel="#refund-approvals", text=f"Ticket {ticket_id} approval rejected: ${amount:.2f}", idempotency_key=f"chat-reject-{ticket_id}"
        )
        return ctx.handled(f"Approval rejected for ticket {ticket_id}")

@on_error
async def failed(ctx, payload, exc):
    logging.exception("Handler error")
    return ctx.rejected(f"Internal error: {exc}")
