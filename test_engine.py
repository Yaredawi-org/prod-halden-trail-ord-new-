import subprocess, json, sys, os, time
import pytest

def _run_engine():
    # Start the engine subprocess
    proc = subprocess.Popen(
        [sys.executable, "-u", "main.py"],
        cwd=os.path.dirname(__file__),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    return proc

def _send(req, proc):
    line = json.dumps(req, separators=(',', ':')) + "\n"
    proc.stdin.write(line)
    proc.stdin.flush()

def _read(proc):
    return json.loads(proc.stdout.readline().strip())

def test_health():
    proc = _run_engine()
    req = {"id": "1", "method": "health", "params": {}}
    _send(req, proc)
    resp = _read(proc)
    assert resp["id"] == "1"
    assert resp["result"]["ok"] is True
    proc.terminate()

def test_deliver_auto_approved():
    proc = _run_engine()
    # Send a ticket with amount below limit
    req = {
        "id": "2",
        "method": "deliver",
        "params": {
            "kind": "ticket.created",
            "virtual_now": "2026-12-01T00:00:00Z",
            "payload": {
                "ticket_id": "T-100",
                "amount": 150,
                "reason": "new laptop"
            }
        }
    }
    _send(req, proc)
    # No world.call expected, directly get final response
    resp = _read(proc)
    assert resp["id"] == "2"
    assert resp["result"]["status"] == "handled"
    assert "auto‑approved" in resp["result"]["summary"]
    proc.terminate()

def test_deliver_requires_approval():
    proc = _run_engine()
    # Ticket above approval limit
    req = {
        "id": "3",
        "method": "deliver",
        "params": {
            "kind": "ticket.created",
            "virtual_now": "2026-12-01T00:00:00Z",
            "payload": {
                "ticket_id": "T-200",
                "amount": 500,
                "reason": "high‑end workstation"
            }
        }
    }
    _send(req, proc)
    # Engine should emit a world.call first
    call = _read(proc)
    assert call["method"] == "world.call"
    assert call["params"]["tool_name"] == "teamchat_request_approval"
    cid = call["id"]
    # Respond to the world.call
    resp_to_call = {"id": cid, "result": {"ok": True}}
    _send(resp_to_call, proc)
    # Now read the final deliver response
    final = _read(proc)
    assert final["id"] == "3"
    assert final["result"]["status"] == "handled"
    assert "approval requested" in final["result"]["summary"]
    proc.terminate()
