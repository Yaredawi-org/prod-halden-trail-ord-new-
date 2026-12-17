import subprocess, json, uuid, time

def _start_process():
    return subprocess.Popen(
        ["python", "-u", "app.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

def _send(req, proc):
    proc.stdin.write(json.dumps(req, separators=(',', ':')) + "\n")
    proc.stdin.flush()

def _read(proc):
    return proc.stdout.readline().strip()

def test_health():
    proc = _start_process()
    req = {"id": str(uuid.uuid4()), "method": "health", "params": {}}
    _send(req, proc)
    resp = json.loads(_read(proc))
    assert resp["id"] == req["id"]
    assert resp["result"]["ok"] is True
    proc.terminate()

def test_refund_over_limit_requires_approval():
    proc = _start_process()
    # Send a refund request that exceeds the approval limit
    req_id = str(uuid.uuid4())
    deliver = {
        "id": req_id,
        "method": "deliver",
        "params": {
            "kind": "refund_requested",
            "virtual_now": "2026-12-17T00:00:00Z",
            "payload": {
                "request_id": "r123",
                "amount": 500.0,
                "policy_params": {"approval_limit_usd": 300.0}
            }
        }
    }
    _send(deliver, proc)
    # First response should be a world.call
    world_call = json.loads(_read(proc))
    assert world_call["method"] == "world.call"
    # Respond to the world.call with an ok result
    resp_to_world = {
        "id": world_call["id"],
        "result": {"ok": True}
    }
    _send(resp_to_world, proc)
    # Final deliver response
    final = json.loads(_read(proc))
    assert final["id"] == req_id
    assert final["result"]["status"] == "rejected"
    assert "escalated" in final["result"]["summary"].lower()
    proc.terminate()

def test_refund_under_limit_is_handled():
    proc = _start_process()
    req_id = str(uuid.uuid4())
    deliver = {
        "id": req_id,
        "method": "deliver",
        "params": {
            "kind": "refund_requested",
            "virtual_now": "2026-12-17T00:00:00Z",
            "payload": {
                "request_id": "r124",
                "amount": 150.0,
                "policy_params": {"approval_limit_usd": 300.0}
            }
        }
    }
    _send(deliver, proc)
    final = json.loads(_read(proc))
    assert final["id"] == req_id
    assert final["result"]["status"] == "handled"
    assert "approved" in final["result"]["summary"].lower()
    proc.terminate()
