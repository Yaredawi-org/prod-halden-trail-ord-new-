import subprocess
import json
import sys
import time

def run_bot(requests):
    """Start the bot subprocess, feed it a list of request dicts, and collect all output lines."""
    proc = subprocess.Popen(
        ["python3", "-u", "main.py"],
        cwd=".",
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    # Send each request as a JSON line
    for req in requests:
        proc.stdin.write(json.dumps(req) + "\n")
        proc.stdin.flush()
    # Close stdin to signal EOF after all requests
    proc.stdin.close()
    # Read all output lines
    outputs = []
    for line in proc.stdout:
        outputs.append(line.strip())
    proc.wait(timeout=5)
    return outputs

def parse_responses(lines, request_id):
    """Return a list of parsed JSON messages that have the given request_id (including world.call with id null)."""
    msgs = []
    for l in lines:
        try:
            obj = json.loads(l)
        except json.JSONDecodeError:
            continue
        if obj.get('id') == request_id or obj.get('id') is None:
            msgs.append(obj)
    return msgs

def test_health():
    req = {"id": 1, "method": "health", "params": {}}
    out = run_bot([req])
    resp = parse_responses(out, 1)[0]
    assert resp["result"]["ok"] is True

def test_refund_within_limit():
    req = {
        "id": 2,
        "method": "deliver",
        "params": {
            "kind": "refund_requested",
            "virtual_now": "2026-11-15",
            "payload": {"amount": 100, "category": "books"}
        }
    }
    out = run_bot([req])
    resp = parse_responses(out, 2)[0]
    assert resp["result"]["status"] == "handled"
    assert "auto‑approved" in resp["result"]["summary"]

def test_refund_over_limit():
    req = {
        "id": 3,
        "method": "deliver",
        "params": {
            "kind": "refund_requested",
            "virtual_now": "2026-11-15",
            "payload": {"amount": 400, "category": "books"}
        }
    }
    out = run_bot([req])
    resp = parse_responses(out, 3)[0]
    assert resp["result"]["status"] == "deferred"
    assert "requires human review" in resp["result"]["summary"]

def test_hardware_request_requires_approval():
    req = {
        "id": 4,
        "method": "deliver",
        "params": {
            "kind": "hardware_request_submitted",
            "virtual_now": "2026-11-15",
            "payload": {"amount": 500, "request_id": "req-123", "idempotency_key": "key-abc"}
        }
    }
    out = run_bot([req])
    msgs = parse_responses(out, 4)
    # First message should be the world.call
    world_call = msgs[0]
    assert world_call["method"] == "world.call"
    assert world_call["params"]["tool_name"] == "teamchat_request_approval"
    # Final response
    final = msgs[-1]
    assert final["result"]["status"] == "deferred"
    assert "manual approval" in final["result"]["summary"]

def test_overdue_schedule():
    req = {
        "id": 5,
        "method": "deliver",
        "params": {
            "kind": "schedule.overdue_check",
            "virtual_now": "2026-11-20",
            "payload": {}
        }
    }
    out = run_bot([req])
    msgs = parse_responses(out, 5)
    # Expect a world.call to post a notification
    world_call = msgs[0]
    assert world_call["method"] == "world.call"
    assert world_call["params"]["tool_name"] == "teamchat_post"
    assert "#it-ops" in world_call["params"]["arguments"]["channel"]
    final = msgs[-1]
    assert final["result"]["status"] == "handled"
    assert "notification sent" in final["result"]["summary"]
