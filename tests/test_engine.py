import io, json
import pytest
from engine import RefundBot
from datetime import datetime, timedelta, timezone

@pytest.fixture
def bot():
    return RefundBot()

def _run_request(bot, request):
    stdin = io.StringIO()
    stdout = io.StringIO()
    response = bot.handle(request, stdin, stdout)
    # capture any world.call messages emitted
    stdout.seek(0)
    calls = [json.loads(line) for line in stdout.read().splitlines()]
    return response, calls, stdin, stdout

def test_health(bot):
    req = {"id": "1", "method": "health", "params": {}}
    resp, calls, _, _ = _run_request(bot, req)
    assert resp["result"]["ok"] is True
    assert calls == []

def test_ticket_auto_approve(bot):
    req = {
        "id": "2",
        "method": "deliver",
        "params": {
            "kind": "ticket.created",
            "payload": {"amount": 100, "request_id": "req-1", "user": "alice", "item": "laptop"},
            "virtual_now": datetime.now(timezone.utc).isoformat()
        }
    }
    # No world.call response needed because bot does not wait for a response on assets_assign_loan (it just emits and continues)
    resp, calls, _, _ = _run_request(bot, req)
    assert resp["result"]["status"] == "handled"
    assert any(call["method"] == "world.call" and call["params"]["tool_name"] == "assets_assign_loan" for call in calls)
    # loan should be recorded
    assert any(loan["id"] == "req-1" for loan in bot.loans)

def test_ticket_requires_approval(bot):
    req = {
        "id": "3",
        "method": "deliver",
        "params": {
            "kind": "ticket.created",
            "payload": {"amount": 500, "request_id": "req-2", "user": "bob", "item": "server"},
            "virtual_now": datetime.now(timezone.utc).isoformat()
        }
    }
    resp, calls, _, _ = _run_request(bot, req)
    assert resp["result"]["status"] == "deferred"
    assert any(call["method"] == "world.call" and call["params"]["tool_name"] == "teamchat_request_approval" for call in calls)
    # loan not yet created
    assert not any(loan["id"] == "req-2" for loan in bot.loans)

def test_approval_granted(bot):
    # simulate prior request that needed approval
    approval_req = {
        "id": "4",
        "method": "deliver",
        "params": {
            "kind": "approval.decided",
            "payload": {"decision": "approved", "request_id": "req-3", "user": "carol", "item": "monitor"},
            "virtual_now": datetime.now(timezone.utc).isoformat()
        }
    }
    resp, calls, _, _ = _run_request(bot, approval_req)
    assert resp["result"]["status"] == "handled"
    assert any(call["params"]["tool_name"] == "assets_assign_loan" for call in calls)
    assert any(loan["id"] == "req-3" for loan in bot.loans)

def test_overdue_check(bot):
    # create a loan older than 14 days
    old_loan = {
        "id": "old-1",
        "user": "dave",
        "item": "tablet",
        "start": datetime.now(timezone.utc) - timedelta(days=20)
    }
    bot.loans.append(old_loan)
    now_iso = datetime.now(timezone.utc).isoformat()
    req = {
        "id": "5",
        "method": "deliver",
        "params": {
            "kind": "schedule.overdue_check",
            "payload": {},
            "virtual_now": now_iso
        }
    }
    resp, calls, _, _ = _run_request(bot, req)
    assert resp["result"]["status"] == "handled"
    # should have emitted a teamchat_post for the overdue loan
    assert any(call["params"]["tool_name"] == "teamchat_post" for call in calls)
