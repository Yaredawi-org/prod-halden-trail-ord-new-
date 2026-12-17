import subprocess, json, sys, time
import pytest

@pytest.fixture(scope="module")
def proc():
    p = subprocess.Popen([sys.executable, "-u", "main.py"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    yield p
    p.terminate()
    p.wait(timeout=5)

def read_json_line(p):
    line = p.stdout.readline()
    assert line, "No output from process"
    return json.loads(line.strip())

def send_json(p, obj):
    p.stdin.write(json.dumps(obj) + "\n")
    p.stdin.flush()

def test_health(proc):
    send_json(proc, {"id": "1", "method": "health", "params": {}})
    resp = read_json_line(proc)
    assert resp["id"] == "1"
    assert resp["result"]["ok"] is True

def test_deliver_without_world(proc):
    send_json(proc, {"id": "2", "method": "deliver", "params": {"kind": "ticket.created", "virtual_now": "2023-01-01T00:00:00Z", "payload": {"foo": "bar"}}})
    resp = read_json_line(proc)
    assert resp["id"] == "2"
    assert resp["result"]["status"] == "handled"

def test_deliver_with_world(proc):
    send_json(proc, {"id": "3", "method": "deliver", "params": {"kind": "refund_requested", "virtual_now": "2023-01-02T00:00:00Z", "payload": {"trigger_world": True, "amount": 500}}})
    # First response should be the world.call request
    world_req = read_json_line(proc)
    assert world_req["method"] == "world.call"
    call_id = world_req["id"]
    # Respond to the world call
    send_json(proc, {"id": call_id, "result": {"ok": True}})
    # Final deliver response
    final_resp = read_json_line(proc)
    assert final_resp["id"] == "3"
    assert final_resp["result"]["status"] == "handled"
