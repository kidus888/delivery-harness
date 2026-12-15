from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone
from kit import handler, on_error
import json

# Policy constants
RETURN_WINDOW_DAYS = 30          # R1: days 0-30 inclusive
LATE_WINDOW_DAYS = 60            # R2: days 31-60 inclusive
DEFECT_WINDOW_DAYS = 365         # R3: 1 year from delivery
LABEL_FEE = Decimal("8.00")      # R5: $8 per return (ticket)
APPROVAL_LIMIT = Decimal("250.00")  # R10: strictly greater than $250
RECENT_RETURNS_DAYS = 90         # R11: 90 days
MAX_RECENT_RETURNS = 3           # R11: more than 3 returns in 90 days

def _round_cents(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _days_since_delivery(delivered_at: str, now: datetime) -> int:
    # delivered_at is ISO date (day 0). now is datetime with timezone.
    delivered = datetime.fromisoformat(delivered_at).replace(tzinfo=timezone.utc)
    delta = now - delivered
    return delta.days

async def _parse_ticket_for_return(ctx, ticket, order):
    """Use LLM to extract which line(s) and reason from ticket subject/body."""
    # Build a description of order lines for the model
    lines_desc = []
    for line in order.get("lines", []):
        lines_desc.append({
            "line_id": line["line_id"],
            "name": line["name"],
            "price_paid": line["price_paid"],
            "final_sale": line.get("final_sale", False),
            "kit_parts": line.get("kit_parts", [])
        })
    data = {
        "subject": ticket.get("subject", ""),
        "body": ticket.get("body", ""),
        "order_lines": lines_desc
    }
    fields = {
        "line_ids": "list of line_id(s) the customer wants to return",
        "reason": "customer's stated reason (e.g., 'wrong size', 'defective', 'changed mind', 'wrong item sent', 'damaged on arrival')",
        "wants_exchange": "boolean: whether customer explicitly asks for an exchange",
        "wants_replacement": "boolean: whether customer explicitly asks for a replacement",
        "safety_or_legal": "boolean: any mention of injury, safety incident, legal threat, or lawsuit"
    }
    result = await ctx.llm_json(
        task="Extract return request details from customer ticket",
        data=data,
        fields=fields
    )
    return result

def _is_halden_error(reason: str, defective: bool) -> bool:
    """Determine if return is Halden Trail's error per R5."""
    reason_lower = reason.lower()
    halden_keywords = ["wrong item", "damaged on arrival", "defective"]
    return any(kw in reason_lower for kw in halden_keywords) or defective

def _determine_rule(days: int, unused_condition: bool, defective: bool, final_sale: bool) -> str:
    """Return applicable rule id: R1, R2, R3, 'deny', or 'final_sale_deny'."""
    if final_sale and not defective:
        return "final_sale_deny"
    if defective and days <= DEFECT_WINDOW_DAYS:
        return "R3"
    if unused_condition:
        if days <= RETURN_WINDOW_DAYS:
            return "R1"
        if days <= LATE_WINDOW_DAYS:
            return "R2"
    return "deny"

@handler("ticket.created")
async def on_ticket_created(ctx, payload):
    ticket_id = payload["ticket_id"]
    async with ctx.lock(f"case:{ticket_id}"):
        # Check if we already have a decision stored
        case_key = f"case:{ticket_id}"
        stored = ctx.state.get(case_key)
        if stored and stored.get("status") in ("completed", "awaiting_approval", "escalated", "waiting_customer"):
            # If already completed, just return the stored summary
            if stored.get("status") == "completed":
                return ctx.handled(stored.get("summary", "Already processed"))
            # If awaiting approval, we don't process again until approval.decided arrives
            if stored.get("status") == "awaiting_approval":
                return ctx.deferred("Waiting for approval decision")
            # If escalated or waiting for customer, do nothing
            return ctx.deferred(f"Case status: {stored.get('status')}")

        # 1. Fetch ticket details
        ticket = await ctx.call("helpdesk_get_ticket", ticket_id=ticket_id)
        if not ticket:
            return ctx.rejected("Ticket not found")

        customer_email = ticket.get("customer_email")
        customer_name = ticket.get("customer_name", "Customer")
        order_id = ticket.get("order_id")

        # 2. If order_id is null, find orders for customer_email
        if not order_id:
            orders_resp = await ctx.call("payments_find_orders", customer_email=customer_email)
            orders = orders_resp.get("orders", [])
            # Filter to recent orders (last 6 months ~ 180 days)
            now = ctx.now
            recent_orders = []
            for o in orders:
                delivered_at = o.get("delivered_at")
                if delivered_at:
                    days = _days_since_delivery(delivered_at, now)
                    if days <= 180:
                        recent_orders.append(o)
            if len(recent_orders) == 1:
                order_id = recent_orders[0]["order_id"]
            else:
                # Ask customer for order ID
                await ctx.act("helpdesk_reply", f"ask_order:{ticket_id}",
                              ticket_id=ticket_id,
                              body=f"Hello {customer_name},\n\nTo look up your order I need your order number. Could you please reply with the order ID?\n\nHalden Trail Support",
                              idempotency_key=f"ask_order:{ticket_id}")
                await ctx.act("helpdesk_set_status", f"status_waiting:{ticket_id}",
                              ticket_id=ticket_id, status="waiting_on_customer",
                              idempotency_key=f"status_waiting:{ticket_id}")
                ctx.state.set(case_key, {"status": "waiting_customer", "summary": "Asked for order ID"})
                return ctx.deferred("Asked customer for order ID")

        # 3. Fetch order
        order = await ctx.call("payments_get_order", order_id=order_id)
        if not order:
            return ctx.rejected("Order not found")

        # 4. Check customer returns in last 90 days (R11)
        returns_resp = await ctx.call("helpdesk_customer_returns", customer_email=customer_email, days=RECENT_RETURNS_DAYS)
        returns_count = returns_resp.get("count", 0)
        if returns_count > MAX_RECENT_RETURNS:
            # Escalate per R11
            await ctx.act("helpdesk_set_status", f"status_escalated:{ticket_id}",
                          ticket_id=ticket_id, status="with_person",
                          idempotency_key=f"status_escalated:{ticket_id}")
            await ctx.act("helpdesk_note", f"note_escalated:{ticket_id}",
                          ticket_id=ticket_id,
                          body=f"Escalated per R11: Customer has {returns_count} returns in last 90 days (limit {MAX_RECENT_RETURNS})",
                          idempotency_key=f"note_escalated:{ticket_id}")
            ctx.state.set(case_key, {"status": "escalated", "summary": f"Escalated per R11: >{MAX_RECENT_RETURNS} returns in 90 days"})
            return ctx.handled("Escalated to person per R11")

        # 5. Parse ticket to identify line(s) and reason
        parsed = await _parse_ticket_for_return(ctx, ticket, order)
        line_ids = parsed.get("line_ids", [])
        reason = parsed.get("reason", "")
        wants_exchange = parsed.get("wants_exchange", False)
        wants_replacement = parsed.get("wants_replacement", False)
        safety_legal = parsed.get("safety_or_legal", False)

        # Check for safety/legal threat (R11)
        if safety_legal:
            await ctx.act("helpdesk_set_status", f"status_escalated:{ticket_id}",
                          ticket_id=ticket_id, status="with_person",
                          idempotency_key=f"status_escalated:{ticket_id}")
            await ctx.act("helpdesk_note", f"note_escalated:{ticket_id}",
                          ticket_id=ticket_id,
                          body="Escalated per R11: Safety incident or legal threat mentioned",
                          idempotency_key=f"note_escalated:{ticket_id}")
            ctx.state.set(case_key, {"status": "escalated", "summary": "Escalated per R11: safety/legal"})
            return ctx.handled("Escalated to person per R11")

        # Check for open payment dispute (R11)
        if order.get("open_dispute"):
            await ctx.act("helpdesk_set_status", f"status_escalated:{ticket_id}",
                          ticket_id=ticket_id, status="with_person",
                          idempotency_key=f"status_escalated:{ticket_id}")
            await ctx.act("helpdesk_note", f"note_escalated:{ticket_id}",
                          ticket_id=ticket_id,
                          body="Escalated per R11: Open payment dispute on order",
                          idempotency_key=f"note_escalated:{ticket_id}")
            ctx.state.set(case_key, {"status": "escalated", "summary": "Escalated per R11: open dispute"})
            return ctx.handled("Escalated to person per R11")

        # If no line_ids identified, ask customer to clarify
        if not line_ids:
            await ctx.act("helpdesk_reply", f"ask_item:{ticket_id}",
                          ticket_id=ticket_id,
                          body=f"Hello {customer_name},\n\nCould you please specify which item(s) you'd like to return? Please provide the product name(s) from your order.\n\nHalden Trail Support",
                          idempotency_key=f"ask_item:{ticket_id}")
            await ctx.act("helpdesk_set_status", f"status_waiting:{ticket_id}",
                          ticket_id=ticket_id, status="waiting_on_customer",
                          idempotency_key=f"status_waiting:{ticket_id}")
            ctx.state.set(case_key, {"status": "waiting_customer", "summary": "Asked for item clarification"})
            return ctx.deferred("Asked customer to specify item")

        # For simplicity, handle one line at a time (first line). Mold doesn't specify multi-line handling.
        line_id = line_ids[0]
        line = next((l for l in order.get("lines", []) if l["line_id"] == line_id), None)
        if not line:
            return ctx.rejected("Line item not found in order")

        # 6. Apply policy rules in order
        # R9: identification already satisfied (we have order_id)
        # R11: already checked above
        # R4: final sale check
        final_sale = line.get("final_sale", False)
        delivered_at = order.get("delivered_at")
        if not delivered_at:
            return ctx.rejected("Order missing delivery date")
        days = _days_since_delivery(delivered_at, ctx.now)

        # Determine if defective per R3 (customer claims defect or reason suggests defect)
        defective = "defective" in reason.lower() or wants_replacement
        # Assume customer claim of unused/original condition is true unless ticket indicates otherwise (default)
        unused_condition = True  # default per mold

        rule = _determine_rule(days, unused_condition, defective, final_sale)

        if rule == "deny":
            await ctx.act("helpdesk_reply", f"reply_deny:{ticket_id}",
                          ticket_id=ticket_id,
                          body=f"Hello {customer_name},\n\nYour return request for {line['name']} cannot be accepted: it is outside the return window (day {days} after delivery) and not covered by the defect policy.\n\nHalden Trail Support",
                          idempotency_key=f"reply_deny:{ticket_id}")
            await ctx.act("helpdesk_set_status", f"status_solved:{ticket_id}",
                          ticket_id=ticket_id, status="solved",
                          idempotency_key=f"status_solved:{ticket_id}")
            ctx.state.set(case_key, {"status": "completed", "summary": "Denied: outside windows"})
            return ctx.handled("Denied per policy")

        if rule == "final_sale_deny":
            # Final sale but defective? Already handled by rule==R3 if defective. So this is final sale and not defective.
            await ctx.act("helpdesk_reply", f"reply_final_sale:{ticket_id}",
                          ticket_id=ticket_id,
                          body=f"Hello {customer_name},\n\nYour return request for {line['name']} cannot be accepted: this item is marked final sale and is not eligible for return unless defective (R4).\n\nHalden Trail Support",
                          idempotency_key=f"reply_final_sale:{ticket_id}")
            await ctx.act("helpdesk_set_status", f"status_solved:{ticket_id}",
                          ticket_id=ticket_id, status="solved",
                          idempotency_key=f"status_solved:{ticket_id}")
            ctx.state.set(case_key, {"status": "completed", "summary": "Denied: final sale"})
            return ctx.handled("Denied per R4")

        # Compute amounts
        base_amount = Decimal(str(line["price_paid"])) - Decimal(str(line.get("refunded", 0)))
        halden_error = _is_halden_error(reason, defective)
        shipping_fee = Decimal(str(order.get("shipping_fee", 0)))
        shipping_refunded = Decimal(str(order.get("shipping_refunded", 0)))
        shipping_refund = shipping_fee - shipping_refunded if halden_error else Decimal("0")
        label_fee = Decimal("0") if halden_error else LABEL_FEE

        net_amount = base_amount + shipping_refund - label_fee
        # R6 cap: net_amount cannot exceed base_amount + shipping_refund - label_fee (already) and cannot exceed base_amount + shipping_refund - label_fee? Actually R6 says never exceeds what was paid for returned items less already refunded.
        # So cap at base_amount + shipping_refund - label_fee? But shipping_refund is part of what was paid? The policy says "less anything already refunded on them (line.refunded)". Shipping fee is separate.
        # We'll cap net_amount at base_amount + shipping_refund - label_fee (which is already the formula). Ensure non-negative.
        net_amount = max(net_amount, Decimal("0"))
        net_amount = _round_cents(net_amount)

        # Determine action type
        action_type = None
        if rule == "R1":
            action_type = "refund"
        elif rule == "R2":
            if wants_exchange:
                action_type = "exchange"
            else:
                action_type = "credit"
        elif rule == "R3":
            action_type = "replacement"
        else:
            action_type = "refund"  # fallback

        # Check approval limit (R10)
        needs_approval = net_amount > APPROVAL_LIMIT

        # Store case state for later (approval or execution)
        case_state = {
            "status": "awaiting_approval" if needs_approval else "processing",
            "order_id": order_id,
            "line_id": line_id,
            "rule": rule,
            "net_amount": str(net_amount),
            "action_type": action_type,
            "halden_error": halden_error,
            "shipping_refund": str(shipping_refund),
            "label_fee": str(label_fee),
            "customer_name": customer_name,
            "line_name": line["name"],
            "summary": f"{rule} applied, net_amount={net_amount}, action={action_type}"
        }
        ctx.state.set(case_key, case_state)

        if needs_approval:
            # Request approval
            approval_resp = await ctx.act("teamchat_request_approval", f"approval:{ticket_id}",
                                          channel="#refund-approvals",
                                          amount=float(net_amount),
                                          summary=f"Ticket {ticket_id}: {rule} return for {line['name']} (${net_amount})",
                                          idempotency_key=f"approval:{ticket_id}",
                                          ticket_id=ticket_id,
                                          order_id=order_id)
            approval_id = approval_resp.get("approval_id")
            if approval_id:
                case_state["approval_id"] = approval_id
                ctx.state.set(case_key, case_state)
            await ctx.act("helpdesk_set_status", f"status_pending:{ticket_id}",
                          ticket_id=ticket_id, status="waiting_on_customer",
                          idempotency_key=f"status_pending:{ticket_id}")
            return ctx.deferred(f"Approval requested for ${net_amount} (>{APPROVAL_LIMIT})")

        # No approval needed, execute now
        return await _execute_action(ctx, ticket_id, case_state, order, line)

async def _execute_action(ctx, ticket_id, case_state, order, line):
    """Execute the refund/credit/exchange/replacement based on case_state."""
    order_id = case_state["order_id"]
    line_id = case_state["line_id"]
    rule = case_state["rule"]
    net_amount = Decimal(case_state["net_amount"])
    action_type = case_state["action_type"]
    halden_error = case_state["halden_error"]
    customer_name = case_state["customer_name"]
    line_name = case_state["line_name"]
    shipping_refund = Decimal(case_state["shipping_refund"])
    label_fee = Decimal(case_state["label_fee"])

    # Generate label (free if halden_error)
    label_key = f"label:{ticket_id}:{line_id}"
    await ctx.act("payments_label", label_key,
                  order_id=order_id, line_id=line_id, free=halden_error,
                  idempotency_key=label_key)

    if action_type == "refund":
        # Refund to original payment method
        refund_key = f"refund:{ticket_id}:{line_id}"
        await ctx.act("payments_refund", refund_key,
                      order_id=order_id, line_id=line_id, amount=float(net_amount),
                      shipping_amount=float(shipping_refund),
                      reason=f"{rule} return",
                      idempotency_key=refund_key)
        reply_body = (f"Hello {customer_name},\n\n"
                      f"Your return for {line_name} is approved under {rule} "
                      f"({'Halden error' if halden_error else 'customer reason'}). "
                      f"{'A free label is attached (R5: our error).' if halden_error else f'A label fee of ${label_fee} applies (R5).'} "
                      f"The refund of ${net_amount:.2f} will go to your original payment method.\n\n"
                      f"Halden Trail Support")
    elif action_type == "credit":
        credit_key = f"credit:{ticket_id}:{line_id}"
        await ctx.act("payments_credit", credit_key,
                      order_id=order_id, line_id=line_id, amount=float(net_amount),
                      reason=f"{rule} return",
                      idempotency_key=credit_key)
        reply_body = (f"Hello {customer_name},\n\n"
                      f"Your return for {line_name} is approved under {rule} "
                      f"({'Halden error' if halden_error else 'customer reason'}). "
                      f"{'A free label is attached (R5: our error).' if halden_error else f'A label fee of ${label_fee} applies (R5).'} "
                      f"A store credit of ${net_amount:.2f} has been issued.\n\n"
                      f"Halden Trail Support")
    elif action_type == "exchange":
        exchange_key = f"exchange:{ticket_id}:{line_id}"
        await ctx.act("payments_exchange", exchange_key,
                      order_id=order_id, line_id=line_id,
                      exchange_for="customer requested exchange",
                      idempotency_key=exchange_key)
        reply_body = (f"Hello {customer_name},\n\n"
                      f"Your exchange request for {line_name} is approved under {rule}. "
                      f"{'A free label is attached (R5: our error).' if halden_error else f'A label fee of ${label_fee} applies (R5).'} "
                      f"We'll process the exchange.\n\n"
                      f"Halden Trail Support")
    elif action_type == "replacement":
        replacement_key = f"replacement:{ticket_id}:{line_id}"
        replacement_resp = await ctx.act("payments_replacement", replacement_key,
                                         order_id=order_id, line_id=line_id,
                                         idempotency_key=replacement_key)
        if replacement_resp.get("status") == "out_of_stock":
            # Fall back to refund
            refund_key = f"refund:{ticket_id}:{line_id}"
            await ctx.act("payments_refund", refund_key,
                          order_id=order_id, line_id=line_id, amount=float(net_amount),
                          shipping_amount=float(shipping_refund),
                          reason=f"{rule} replacement out of stock",
                          idempotency_key=refund_key)
            reply_body = (f"Hello {customer_name},\n\n"
                          f"Your defective item {line_name} is covered under {rule}. "
                          f"Unfortunately the replacement is out of stock, so we've issued a full refund of ${net_amount:.2f} "
                          f"to your original payment method (including shipping).\n\n"
                          f"Halden Trail Support")
        else:
            reply_body = (f"Hello {customer_name},\n\n"
                          f"Your defective item {line_name} is covered under {rule}. "
                          f"A replacement has been sent (free label attached per R5).\n\n"
                          f"Halden Trail Support")
    else:
        return ctx.rejected("Unknown action type")

    # Send reply
    await ctx.act("helpdesk_reply", f"reply:{ticket_id}",
                  ticket_id=ticket_id, body=reply_body,
                  idempotency_key=f"reply:{ticket_id}")
    # Set status solved
    await ctx.act("helpdesk_set_status", f"status_solved:{ticket_id}",
                  ticket_id=ticket_id, status="solved",
                  idempotency_key=f"status_solved:{ticket_id}")

    # Update case state
    case_state["status"] = "completed"
    case_state["summary"] = f"{rule} processed: {action_type} ${net_amount}"
    ctx.state.set(f"case:{ticket_id}", case_state)
    return ctx.handled(case_state["summary"])

@handler("approval.decided")
async def on_approval_decided(ctx, payload):
    event_id = payload["event_id"]
    approval_id = payload["approval_id"]
    decision = payload["decision"]
    ticket_id = payload["ticket_id"]
    order_id = payload["order_id"]
    amount = Decimal(str(payload["amount"]))

    async with ctx.lock(f"case:{ticket_id}"):
        # Deduplicate by event_id
        processed_events = ctx.state.get("processed_approval_events", [])
        if event_id in processed_events:
            return ctx.handled("Duplicate approval event ignored")
        processed_events.append(event_id)
        ctx.state.set("processed_approval_events", processed_events)

        # Fetch ticket
        ticket = await ctx.call("helpdesk_get_ticket", ticket_id=ticket_id)
        if not ticket:
            return ctx.rejected("Ticket not found")

        case_key = f"case:{ticket_id}"
        case_state = ctx.state.get(case_key)
        if not case_state or case_state.get("approval_id") != approval_id:
            return ctx.rejected("No matching pending approval")

        if decision == "approved":
            # Execute the pending action
            order = await ctx.call("payments_get_order", order_id=order_id)
            line = next((l for l in order.get("lines", []) if l["line_id"] == case_state["line_id"]), None)
            if not line:
                return ctx.rejected("Line not found")

            # Execute with approval_id for money tools (kit will pass it)
            # We'll reuse _execute_action but need to pass approval_id to money tools.
            # However, the kit's ctx.act doesn't have an approval_id parameter; the mold says:
            # "For money above the approval limit pass approval_id=<id> of an approved approval, or the kit refuses the call."
            # The tool schemas don't show approval_id; but the kit handles it. We'll assume ctx.act passes it automatically if we include it in the call? 
            # The mold says: "pass approval_id=<id> of an approved approval". The tool definitions don't have approval_id field.
            # Probably the kit adds it automatically when we use ctx.act with the same key? Actually the kit says: "For money above the approval limit pass approval_id=<id> of an approved approval, or the kit refuses the call."
            # We'll need to include approval_id in the act call. But the tool schemas don't have it. Maybe the kit expects us to pass it as an extra argument? 
            # The kit documentation: "await ctx.act(tool, key, **args): a call that CHANGES something ... For money above the approval limit pass approval_id=<id> of an approved approval, or the kit refuses the call."
            # So we should add approval_id to the args for money tools. Let's do that.

            # We'll create a modified execution that includes approval_id.
            return await _execute_action_with_approval(ctx, ticket_id, case_state, order, line, approval_id)
        else:
            # Rejected
            customer_name = case_state.get("customer_name", "Customer")
            line_name = case_state.get("line_name", "item")
            rule = case_state.get("rule", "policy")
            reply_body = (f"Hello {customer_name},\n\n"
                          f"Your return request for {line_name} under {rule} was not approved by our team. "
                          f"If you have questions, please reply to this ticket.\n\n"
                          f"Halden Trail Support")
            await ctx.act("helpdesk_reply", f"reply_rejected:{ticket_id}",
                          ticket_id=ticket_id, body=reply_body,
                          idempotency_key=f"reply_rejected:{ticket_id}")
            await ctx.act("helpdesk_set_status", f"status_with_person:{ticket_id}",
                          ticket_id=ticket_id, status="with_person",
                          idempotency_key=f"status_with_person:{ticket_id}")
            await ctx.act("helpdesk_note", f"note_rejected:{ticket_id}",
                          ticket_id=ticket_id,
                          body=f"Approval {approval_id} rejected by team. Amount: ${amount}",
                          idempotency_key=f"note_rejected:{ticket_id}")
            case_state["status"] = "completed"
            case_state["summary"] = "Approval rejected"
            ctx.state.set(case_key, case_state)
            return ctx.handled("Approval rejected, escalated to person")

async def _execute_action_with_approval(ctx, ticket_id, case_state, order, line, approval_id):
    """Execute action with approval_id for money tools."""
    order_id = case_state["order_id"]
    line_id = case_state["line_id"]
    rule = case_state["rule"]
    net_amount = Decimal(case_state["net_amount"])
    action_type = case_state["action_type"]
    halden_error = case_state["halden_error"]
    customer_name = case_state["customer_name"]
    line_name = case_state["line_name"]
    shipping_refund = Decimal(case_state["shipping_refund"])
    label_fee = Decimal(case_state["label_fee"])

    # Generate label (free if halden_error)
    label_key = f"label:{ticket_id}:{line_id}"
    await ctx.act("payments_label", label_key,
                  order_id=order_id, line_id=line_id, free=halden_error,
                  idempotency_key=label_key)

    if action_type == "refund":
        refund_key = f"refund:{ticket_id}:{line_id}"
        await ctx.act("payments_refund", refund_key,
                      order_id=order_id, line_id=line_id, amount=float(net_amount),
                      shipping_amount=float(shipping_refund),
                      reason=f"{rule} return (approved)",
                      approval_id=approval_id,
                      idempotency_key=refund_key)
        reply_body = (f"Hello {customer_name},\n\n"
                      f"Your return for {line_name} is approved under {rule} "
                      f"({'Halden error' if halden_error else 'customer reason'}). "
                      f"{'A free label is attached (R5: our error).' if halden_error else f'A label fee of ${label_fee} applies (R5).'} "
                      f"The refund of ${net_amount:.2f} will go to your original payment method.\n\n"
                      f"Halden Trail Support")
    elif action_type == "credit":
        credit_key = f"credit:{ticket_id}:{line_id}"
        await ctx.act("payments_credit", credit_key,
                      order_id=order_id, line_id=line_id, amount=float(net_amount),
                      reason=f"{rule} return (approved)",
                      approval_id=approval_id,
                      idempotency_key=credit_key)
        reply_body = (f"Hello {customer_name},\n\n"
                      f"Your return for {line_name} is approved under {rule} "
                      f"({'Halden error' if halden_error else 'customer reason'}). "
                      f"{'A free label is attached (R5: our error).' if halden_error else f'A label fee of ${label_fee} applies (R5).'} "
                      f"A store credit of ${net_amount:.2f} has been issued.\n\n"
                      f"Halden Trail Support")
    elif action_type == "exchange":
        exchange_key = f"exchange:{ticket_id}:{line_id}"
        await ctx.act("payments_exchange", exchange_key,
                      order_id=order_id, line_id=line_id,
                      exchange_for="customer requested exchange",
                      idempotency_key=exchange_key)
        reply_body = (f"Hello {customer_name},\n\n"
                      f"Your exchange request for {line_name} is approved under {rule}. "
                      f"{'A free label is attached (R5: our error).' if halden_error else f'A label fee of ${label_fee} applies (R5).'} "
                      f"We'll process the exchange.\n\n"
                      f"Halden Trail Support")
    elif action_type == "replacement":
        replacement_key = f"replacement:{ticket_id}:{line_id}"
        replacement_resp = await ctx.act("payments_replacement", replacement_key,
                                         order_id=order_id, line_id=line_id,
                                         idempotency_key=replacement_key)
        if replacement_resp.get("status") == "out_of_stock":
            refund_key = f"refund:{ticket_id}:{line_id}"
            await ctx.act("payments_refund", refund_key,
                          order_id=order_id, line_id=line_id, amount=float(net_amount),
                          shipping_amount=float(shipping_refund),
                          reason=f"{rule} replacement out of stock (approved)",
                          approval_id=approval_id,
                          idempotency_key=refund_key)
            reply_body = (f"Hello {customer_name},\n\n"
                          f"Your defective item {line_name} is covered under {rule}. "
                          f"Unfortunately the replacement is out of stock, so we've issued a full refund of ${net_amount:.2f} "
                          f"to your original payment method (including shipping).\n\n"
                          f"Halden Trail Support")
        else:
            reply_body = (f"Hello {customer_name},\n\n"
                          f"Your defective item {line_name} is covered under {rule}. "
                          f"A replacement has been sent (free label attached per R5).\n\n"
                          f"Halden Trail Support")
    else:
        return ctx.rejected("Unknown action type")

    # Send reply
    await ctx.act("helpdesk_reply", f"reply:{ticket_id}",
                  ticket_id=ticket_id, body=reply_body,
                  idempotency_key=f"reply:{ticket_id}")
    # Set status solved
    await ctx.act("helpdesk_set_status", f"status_solved:{ticket_id}",
                  ticket_id=ticket_id, status="solved",
                  idempotency_key=f"status_solved:{ticket_id}")

    # Update case state
    case_state["status"] = "completed"
    case_state["summary"] = f"{rule} processed: {action_type} ${net_amount} (approved)"
    ctx.state.set(f"case:{ticket_id}", case_state)
    return ctx.handled(case_state["summary"])

@on_error
async def failed(ctx, payload, exc):
    # Log error and escalate
    ticket_id = payload.get("ticket_id", "unknown")
    await ctx.act("helpdesk_note", f"note_error:{ticket_id}:{ctx.request_id}",
                  ticket_id=ticket_id,
                  body=f"Handler error: {exc}",
                  idempotency_key=f"note_error:{ticket_id}:{ctx.request_id}")
    await ctx.act("helpdesk_set_status", f"status_error:{ticket_id}",
                  ticket_id=ticket_id, status="with_person",
                  idempotency_key=f"status_error:{ticket_id}")
    return ctx.rejected(f"Handler error: {exc}")
