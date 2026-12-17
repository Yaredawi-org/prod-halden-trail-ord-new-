import subprocess, sys, json, uuid, pathlib

def run_app():
    cwd = pathlib.Path(__file__).parent.parent
    return subprocess.Popen([sys.executable, "-u", "main.py"], cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

def send_req(proc, method, params):
    req_id = str(uuid.uuid4())
    req = {"id": req_id, "method": method, "params": params}
    proc.stdin.write(json.dumps(req) + "\n")
    proc.stdin.flush()
    return req_id

def read_line(proc):
    return json.loads(proc.stdout.readline())

def test_health():
    proc = run_app()
    rid = send_req(proc, "health", {})
    resp = read_line(proc)
    assert resp["id"] == rid
    assert resp["result"]["ok"] is True
    proc.terminate()

def test_ticket_requires_approval():
    proc = run_app()
    rid = send_req(proc, "deliver", {"kind": "ticket.created", "virtual_now": "2023-01-01T00:00:00", "payload": {"ticket": {"id": "t1", "amount": 500}}})
    call = read_line(proc)
    assert call["method"] == "world.call"
    proc.stdin.write(json.dumps({"id": call["id"], "result": {"ok": True}}) + "\n")
    proc.stdin.flush()
    final = read_line(proc)
    assert final["id"] == rid
    assert final["result"]["status"] == "deferred"
    proc.terminate()

def test_approval_granted():
    proc = run_app()
    rid = send_req(proc, "deliver", {"kind": "approval.decided", "virtual_now": "2023-01-01T00:00:00", "payload": {"ticket_id": "t1", "decision": {"approved": True}}})
    call = read_line(proc)
    assert call["method"] == "world.call"
    proc.stdin.write(json.dumps({"id": call["id"], "result": {"ok": True}}) + "\n")
    proc.stdin.flush()
    final = read_line(proc)
    assert final["result"]["status"] == "handled"
    proc.terminate()
