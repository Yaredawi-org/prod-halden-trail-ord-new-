import sys, subprocess, json, os

def send_request(proc, request):
    proc.stdin.write((json.dumps(request) + '\n').encode())
    proc.stdin.flush()
    line = proc.stdout.readline()
    return json.loads(line)

def test_health():
    proc = subprocess.Popen([sys.executable, '-u', 'bot.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    resp = send_request(proc, {"id": "1", "method": "health", "params": {}})
    assert resp["result"]["ok"] is True
    proc.terminate()

def test_refund_approve():
    proc = subprocess.Popen([sys.executable, '-u', 'bot.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    # health ping
    send_request(proc, {"id": "h", "method": "health", "params": {}})
    payload = {"ticket_id": "T123", "amount": 100, "category": "software", "idempotency_key": "abc"}
    deliver_req = {"id": "2", "method": "deliver", "params": {"kind": "refund_requested", "virtual_now": "2026-12-15", "payload": payload}}
    proc.stdin.write((json.dumps(deliver_req) + '\n').encode())
    proc.stdin.flush()
    # first line should be world.call
    call_line = proc.stdout.readline()
    call_msg = json.loads(call_line)
    assert call_msg["method"] == "world.call"
    # mock response to world.call
    proc.stdin.write((json.dumps({"id": call_msg["id"], "result": {}}) + '\n').encode())
    proc.stdin.flush()
    # final response
    final_line = proc.stdout.readline()
    final = json.loads(final_line)
    assert final["result"]["status"] == "handled"
    assert "Approved refund" in final["result"]["summary"]
    proc.terminate()
