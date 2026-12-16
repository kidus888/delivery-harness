"""What Sim Hours' Factory contract v1 guide asks of the front door: identical answers to a repeated order,
nothing built on Check contract's synthetic world, versions as strings like "1.0.0", and the world's signed
webhooks (approval.decided) reaching the live app."""
import asyncio
import base64
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from harness import config

from harness import frontdoor
from harness.frontdoor import Hooks, webhook_keys, webhook_signature
from harness.orders import public_release, semver
from harness.store import Store

REAL = {"mcp_url": "https://simhours.example/api/mcp/runs/r1", "factory_token": "f", "app_token": "a",
        "webhook_secret": "whsec_" + base64.b64encode(b"w" * 32).decode()}


class FakeFactory:
    def __init__(self):
        self.started = []

    def start(self, order_id):
        self.started.append(order_id)


class FakeTraffic:
    def __init__(self):
        self.got = []

    async def deliver(self, pid, body, timeout):
        self.got.append(body)
        if pid not in ("live-product",):
            return {"status": "rejected", "summary": "no live version of this product"}, ""
        return {"status": "handled", "summary": f"did {body['kind']}"}, "v2"


@pytest.fixture
def door(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "RECORDS", tmp_path / "records")      # never the repository's real records
    monkeypatch.setattr(frontdoor, "store", Store(tmp_path / "h.db"), raising=False)
    monkeypatch.setattr(frontdoor, "factory", FakeFactory(), raising=False)
    monkeypatch.setattr(frontdoor, "traffic", FakeTraffic(), raising=False)
    return frontdoor


def call(fn, **a):
    return asyncio.run(fn(a))


def test_versions_read_the_way_sim_hours_writes_them():
    assert [semver(v) for v in ("v1", "v2", "v3", "1.2.0", "")] == ["1.0.0", "1.1.0", "1.2.0", "1.2.0", ""]


def test_the_release_names_our_product_a_webhook_address_and_no_local_paths(monkeypatch):
    rel = {"product_id": "p", "version": "v2", "commit_sha": "a" * 40, "repo_url": "file:///home/someone/var/remotes/p.git", "notes": "n"}
    monkeypatch.delenv("HARNESS_PUBLIC_URL", raising=False)
    assert public_release(rel, "p") == {"product_id": "p", "version": "1.1.0", "commit_sha": "a" * 40, "notes": "n"}
    monkeypatch.setenv("HARNESS_PUBLIC_URL", "https://door.example/")
    out = public_release({**rel, "repo_url": "https://github.com/o/p"}, "p")
    assert out["webhook_url"] == "https://door.example/hooks/p" and out["repo_url"] == "https://github.com/o/p"


def test_check_contract_orders_are_answered_the_same_twice_and_build_nothing(door):
    order = dict(order_id="check-order_id", run_id="check-run_id", kind="new_product", client_name="Check", request_text="x", world={})
    first = call(door.submit_order, **order)
    assert first["accepted"] and call(door.submit_order, **order) == first        # idempotent on order_id: the very same answer
    assert door.factory.started == []                                               # a synthetic world: nothing to build
    assert not door.real_world({"mcp_url": "check-mcp_url"}) and not door.real_world({"mcp_url": "http://example.com/mcp"})
    assert door.real_world({"mcp_url": "http://127.0.0.1:9001/mcp"})              # the local stand-in world is real
    status = call(door.order_status, order_id="check-order_id")
    assert status["state"] in ("queued", "discovering", "building", "testing", "deploying", "live", "failed")
    change = dict(order_id="check-change", run_id="check-run_id", kind="change", product_id="check-product_id", request_text="y", world={})
    assert call(door.submit_order, **change)["accepted"]                            # a change request is accepted
    d = dict(product_id="check-product_id", request_id="check-req", kind="ticket.created", virtual_now="2026-12-15T09:00:00Z", payload={})
    assert call(door.deliver, **d) == call(door.deliver, **d)                       # idempotent on request_id
    assert door.store.q("SELECT order_id FROM orders WHERE state NOT IN ('live','failed') AND stage != 'contract-check'") == []


def test_a_real_order_starts_the_factory_and_a_change_finds_the_runs_product(door):
    first = call(door.submit_order, order_id="o1", run_id="r1", kind="new_product", client_name="Halden Trail", request_text="x", world=REAL)
    assert door.factory.started == ["o1"]
    ch = call(door.submit_order, order_id="o2", run_id="r1", kind="change", product_id="o1", request_text="holiday", world=REAL)
    assert ch["accepted"] and ch["product_id"] == first["product_id"] and door.factory.started == ["o1", "o2"]
    stranger = call(door.submit_order, order_id="o3", run_id="r9", kind="change", product_id="nope", request_text="y", world=REAL)
    assert stranger["accepted"] is False


def test_the_next_run_of_a_scenario_reuses_order_and_ticket_ids_and_is_still_new(door):
    """Sim Hours sends "halden-order-1" and tickets "TK-101"... in every Halden run (run 2, 2026-12-16, was taken for a
    repeat of run 1 and nothing was built). Ids repeat only within one run."""
    run1 = call(door.submit_order, order_id="halden-order-1", run_id="r1", kind="new_product", client_name="Halden Trail", request_text="x", world=REAL)
    again = call(door.submit_order, order_id="halden-order-1", run_id="r1", kind="new_product", client_name="Halden Trail", request_text="x", world=REAL)
    assert again == run1 and door.factory.started == ["halden-order-1"]          # a repeat within the run: one order
    run2 = call(door.submit_order, order_id="halden-order-1", run_id="r2", kind="new_product", client_name="Halden Trail", request_text="x", world=REAL)
    assert door.factory.started == ["halden-order-1", "halden-order-1"]          # the next run: a new order, built
    assert run2["product_id"] != run1["product_id"]
    assert door.store.one("SELECT run_id FROM orders WHERE order_id='halden-order-1'")["run_id"] == "r2"
    assert door.store.one("SELECT run_id FROM orders WHERE order_id='halden-order-1@r1'")["run_id"] == "r1"
    d = dict(kind="ticket.created", virtual_now="2026-01-05T09:00:00Z", payload={"ticket_id": "TK-101"})
    call(door.deliver, product_id=run1["product_id"], request_id="TK-101", **d)
    call(door.deliver, product_id=run1["product_id"], request_id="TK-101", **d)  # a repeat within run 1: answered, not run again
    assert len(door.traffic.got) == 1
    call(door.deliver, product_id=run2["product_id"], request_id="TK-101", **d)  # run 2's TK-101 goes to run 2's app
    assert len(door.traffic.got) == 2 and door.traffic.got[-1]["product_id"] == run2["product_id"]


def test_order_status_gives_the_release_as_a_version_string(door):
    call(door.submit_order, order_id="o1", run_id="r1", kind="new_product", client_name="Halden Trail", request_text="x", world=REAL)
    door.store.update("orders", "order_id", "o1", state="live", release={"version": "v1", "commit_sha": "b" * 40})
    assert call(door.order_status, order_id="o1")["release"] == "1.0.0"


def test_the_worlds_signed_webhooks_reach_the_live_app_once(door):
    door.store.put("products", product_id="live-product", client_name="c", created=time.time())
    door.store.update("products", "product_id", "live-product", world=REAL)
    app = Hooks(None)
    key = webhook_keys(REAL["webhook_secret"])[0]

    async def post(path, body, wid="msg_1", sign_key=key, ts=None):
        ts = ts or str(int(time.time()))
        headers = [(b"webhook-id", wid.encode()), (b"webhook-timestamp", ts.encode()),
                   (b"webhook-signature", f"v1,{webhook_signature(sign_key, wid, ts, body)}".encode())]
        sent, chunks = [], [{"type": "http.request", "body": body, "more_body": False}]

        async def receive():
            return chunks.pop(0)

        async def send(m):
            sent.append(m)
        await app({"type": "http", "method": "POST", "path": path, "headers": headers}, receive, send)
        await asyncio.gather(*list(app.tasks))
        return sent[0]["status"]

    event = json.dumps({"type": "approval.decided", "timestamp": "2026-12-15T13:20:00Z",
                        "data": {"approval_id": "ap_1", "subject": "refund", "amount": 30000, "decision": "approved", "by": "rosa"}}).encode()

    async def scenario():
        assert await post("/hooks/live-product", event) == 200
        assert await post("/hooks/live-product", event) == 200                     # the same webhook-id again: handled once
        assert await post("/hooks/live-product", event, wid="msg_2", sign_key=b"wrong") == 401
        assert await post("/hooks/live-product", event, wid="msg_3", ts=str(int(time.time()) - 3600)) == 401
        assert await post("/hooks/someone-else", event, wid="msg_4") == 404
    asyncio.run(scenario())
    got = door.traffic.got
    assert len(got) == 1 and got[0]["kind"] == "approval.decided" and got[0]["request_id"] == "hook:msg_1"
    assert got[0]["payload"]["approval_id"] == "ap_1" and got[0]["payload"]["decision"] == "approved"


def test_a_decision_that_names_only_the_approval_finds_its_case(monkeypatch, tmp_path):
    from harness import kit
    from harness.kit import serve
    monkeypatch.setenv("KIT_WORLD_URL", "http://127.0.0.1:9/mcp")
    monkeypatch.setenv("KIT_STATE", str(tmp_path / "state.db"))
    monkeypatch.setenv("KIT_GUARD", '{"money_tools": {"payments_refund": "amount"}, "approval_limit": 25000}')
    rt = kit.Runtime()
    calls = []

    async def world_call(tool, args):
        calls.append((tool, args))
        return {"approval_id": "ap_7", "status": "pending"} if tool == "teamchat_request_approval" else {"ok": True}
    monkeypatch.setattr(rt.world, "call", world_call)
    monkeypatch.setattr(serve, "rt", rt)
    monkeypatch.setitem(kit.HANDLERS, "ticket.created", None)
    monkeypatch.setitem(kit.HANDLERS, "approval.decided", None)

    @kit.handler("ticket.created")
    async def ask(ctx, p):
        await ctx.act("teamchat_request_approval", f"approval:{p['ticket_id']}", channel="refund-approvals", amount=30000)
        return ctx.deferred("waiting for approval")

    @kit.handler("approval.decided")
    async def pay(ctx, p):
        await ctx.act("payments_refund", f"refund:{p['ticket_id']}", amount=30000)
        return ctx.handled(f"paid {p['ticket_id']}")

    def run(body):
        return asyncio.run(serve.run_once(body))
    assert run({"request_id": "r1", "kind": "ticket.created", "virtual_now": "2026-12-14T09:00:00-05:00",
                "payload": {"ticket_id": "T-9", "order_id": "HT-1"}})["status"] == "deferred"
    out = run({"request_id": "hook:msg_1", "kind": "approval.decided", "virtual_now": "",
               "payload": {"approval_id": "ap_7", "subject": "refund", "amount": 30000, "decision": "approved", "by": "rosa"}})
    assert out["status"] == "handled" and out["summary"] == "paid T-9"
    assert [t for t, _ in calls] == ["teamchat_request_approval", "payments_refund"]


def test_the_call_log_hides_tokens_and_secrets():
    from harness.frontdoor import call_summary
    body = json.dumps({"method": "tools/call", "params": {"name": "submit_order", "arguments": {"order_id": "o1", "world": {
        "mcp_url": "https://w", "factory_token": "eyJsecret1", "app_token": "eyJsecret2", "webhook_secret": "whsec_x", "expires_at": "2026"}}}})
    line = call_summary(body.encode())
    assert "o1" in line and "https://w" in line and "2026" in line
    assert not any(t in line for t in ("eyJsecret1", "eyJsecret2", "whsec_x"))


def test_the_release_deadline_leaves_room_for_the_shift():
    from datetime import datetime, timedelta, timezone

    from harness.orders import Factory
    f = Factory.__new__(Factory)
    f.cfg = {"limits": {"shift_reserve_minutes": 30}}
    soon = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
    t = f._release_by({"world": {"expires_at": soon}}, change=False)
    assert abs(t - (time.time() + 90 * 60)) < 5
    assert abs(f._release_by({"world": {"expires_at": soon}}, change=True) - (time.time() + 118 * 60)) < 5
    assert f._release_by({"world": {"expires_at": "2026-01-05T08:00:00+00:00"}}, change=False) is None   # already past
    assert f._release_by({"world": {}}, change=False) is None


def test_sim_hours_results_are_unwrapped_to_the_service_response():
    from harness.kit.mcpx import ToolError, is_envelope, is_service_result
    outer = {"ok": True, "data": {"replayed": False, "response": {"pages": [{"id": "returns"}]}, "status": "ok", "tool": "policy_list"},
             "error": None, "grade": None}
    assert is_envelope(outer) and is_service_result(outer["data"])
    assert not is_envelope({"ok": True, "data": 1, "extra": 2}) and not is_service_result({"response": 1, "status": "ok"})

    class R:
        is_error, structured_content = False, None

        def __init__(self, v):
            self.content = [type("C", (), {"text": json.dumps(v)})()]
    from harness.kit import mcpx
    remote = mcpx.Remote("http://127.0.0.1:9/mcp")

    async def fake(fn):
        return fake.value
    remote._with_retry = fake
    fake.value = R(outer)
    assert asyncio.run(remote.call("policy_list")) == {"pages": [{"id": "returns"}]}
    fake.value = R({"ok": True, "data": {"persona_id": "rosa", "reply": "hi"}, "error": None, "grade": None})
    assert asyncio.run(remote.call("ask_person")) == {"persona_id": "rosa", "reply": "hi"}
    fake.value = R({"ok": True, "data": {"response": {"code": 503}, "status": "error", "tool": "helpdesk_get_ticket"}, "error": None, "grade": None})
    with pytest.raises(ToolError, match="503"):
        asyncio.run(remote.call("helpdesk_get_ticket"))


def test_the_interview_reads_every_policy_page_first():
    from harness.stages import finish_mold, read_policies

    class World:
        async def call(self, tool, args):
            return {"pages": [{"id": "returns"}, {"id": "shipping"}]} if tool == "policy_list" else {"page": {"text": f"R1 ... {args['page_id']} " + "x" * 1700}}
    services = [{"name": "policy_list", "input_schema": {}}, {"name": "policy_read", "input_schema": {"properties": {"page_id": {}}}}]
    got = asyncio.run(read_policies(World(), services))
    assert [g["tool"] for g in got] == ["policy_list", "policy_read", "policy_read"]
    assert isinstance(got[1]["result"], dict) and len(got[1]["result"]["page"]["text"]) > 1700     # whole, not cut at 1,500
    mold = finish_mold({"rules": [{"id": "R10"}], "delivery_kinds": [{"kind": "ticket.created"}], "guiderails": {"approval_limit": 25000}},
                       {"product_id": "p", "client_name": "c", "request_text": "r"}, {"tools": [], "probes": got}, "v1")
    assert [k["kind"] for k in mold["delivery_kinds"]] == ["ticket.created", "approval.decided"]


def test_the_gate_answers_in_the_shape_the_real_world_showed():
    from harness.gate import MockWorld, wrapped_world
    fixtures = {"helpdesk_get_ticket": [{"when": {"ticket_id": "T1"}, "result": {"ticket_id": "T1", "text": "hi"}}],
                "payments_get_order": [{"result": {"replayed": False, "response": {"order_id": "O1"}, "status": "ok", "tool": "payments_get_order"}}]}
    tools = [{"name": n} for n in fixtures]
    wrapped = MockWorld(tools, fixtures, wrap=True)
    t = asyncio.run(wrapped._fn("helpdesk_get_ticket")({"ticket_id": "T1"}))
    o = asyncio.run(wrapped._fn("payments_get_order")({"order_id": "O1"}))
    assert t == {"replayed": False, "response": {"ticket_id": "T1", "text": "hi"}, "status": "ok", "tool": "helpdesk_get_ticket"}
    assert o["response"] == {"order_id": "O1"}                       # already wrapped: not wrapped twice
    bare = MockWorld(tools, fixtures)
    assert asyncio.run(bare._fn("payments_get_order")({"order_id": "O1"})) == {"order_id": "O1"}
    assert wrapped_world({"samples": [{"tool": "policy_list", "result": {"replayed": False, "response": {}, "status": "ok", "tool": "policy_list"}}]})
    assert not wrapped_world({"samples": [{"tool": "policy_list", "result": {"pages": []}}]})
