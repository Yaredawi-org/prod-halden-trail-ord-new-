import sys, json, subprocess, pytest

def _run_process():
    return subprocess.Popen(
        [sys.executable, "app/main.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

def _send(msg, proc):
    proc.stdin.write(json.dumps(msg) + "\n")
    proc.stdin.flush()
    line = proc.stdout.readline()
    return json.loads(line)

def test_health():
    proc = _run_process()
    resp = _send({"id": "1", "method": "health", "params": {}}, proc)
    assert resp["id"] == "1"
    assert resp["result"]["ok"] is True
    proc.terminate()

def test_hardware_approval_flow():
    proc = _run_process()
    # ensure the process is alive by sending a health ping first
    _send({"id": "h", "method": "health", "params": {}}, proc)

    payload = {"request_id": "req-123", "amount_usd": 500}
    deliver_msg = {
        "id": "d1",
        "method": "deliver",
        "params": {
            "kind": "hardware_request_submitted",
            "virtual_now": "2023-01-01T00:00:00Z",
            "payload": payload
        }
    }
    # Send the deliver request
    proc.stdin.write(json.dumps(deliver_msg) + "\n")
    proc.stdin.flush()

    # The first response should be a world.call request for approval
    call_line = proc.stdout.readline()
    call_msg = json.loads(call_line)
    assert call_msg["method"] == "world.call"
    call_id = call_msg["id"]

    # Respond to the world.call indicating approval succeeded
    approval_resp = {"id": call_id, "result": {"ok": True}}
    proc.stdin.write(json.dumps(approval_resp) + "\n")
    proc.stdin.flush()

    # Now read the final deliver response
    final_line = proc.stdout.readline()
    final_resp = json.loads(final_line)
    assert final_resp["id"] == "d1"
    assert final_resp["result"]["status"] == "handled"
    proc.terminate()
