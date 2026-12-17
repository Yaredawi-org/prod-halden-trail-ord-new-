import subprocess, json, sys, os, time

def run_bot(commands):
    proc = subprocess.Popen(
        [sys.executable, "-u", "main.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    out_lines = []
    def read_line():
        line = proc.stdout.readline()
        if line:
            out_lines.append(line.strip())
        return line
    # Send each command and process interactions
    for cmd in commands:
        proc.stdin.write(json.dumps(cmd) + "\n")
        proc.stdin.flush()
        # If this is a deliver that expects a world.call, handle it
        if cmd["method"] == "deliver":
            # Read the world.call emitted by the bot
            world_line = read_line()
            if world_line:
                world_msg = json.loads(world_line)
                assert world_msg["method"] == "world.call"
                # Respond with ok result
                resp = {"id": world_msg["id"], "result": {"ok": True}}
                proc.stdin.write(json.dumps(resp) + "\n")
                proc.stdin.flush()
            # Now read the final deliver response
            final_line = read_line()
            if final_line:
                final_msg = json.loads(final_line)
                return final_msg
    proc.terminate()
    return None

def test_hardware_request_requires_approval():
    # Health check first
    health_req = {"id": "h1", "method": "health", "params": {}}
    proc = subprocess.Popen(
        [sys.executable, "-u", "main.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    proc.stdin.write(json.dumps(health_req) + "\n")
    proc.stdin.flush()
    health_resp = json.loads(proc.stdout.readline())
    assert health_resp["result"]["ok"] is True
    # Deliver a hardware request exceeding limit
    deliver_req = {
        "id": "d1",
        "method": "deliver",
        "params": {
            "kind": "hardware_request_submitted",
            "virtual_now": "2026-12-17T00:00:00Z",
            "payload": {"amount": 500, "idempotency_key": "req-123"}
        }
    }
    proc.stdin.write(json.dumps(deliver_req) + "\n")
    proc.stdin.flush()
    # Bot should emit world.call
    world_line = proc.stdout.readline()
    world_msg = json.loads(world_line)
    assert world_msg["method"] == "world.call"
    # Respond to world.call
    approval_resp = {"id": world_msg["id"], "result": {"ok": True}}
    proc.stdin.write(json.dumps(approval_resp) + "\n")
    proc.stdin.flush()
    # Final deliver response
    final_line = proc.stdout.readline()
    final_msg = json.loads(final_line)
    assert final_msg["id"] == "d1"
    assert final_msg["result"]["status"] == "handled"
    assert final_msg["result"]["summary"] == "approval obtained"
    proc.terminate()

def test_non_hardware_deliver_no_world_call():
    proc = subprocess.Popen(
        [sys.executable, "-u", "main.py"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    # Simple deliver that does not trigger approval
    deliver_req = {
        "id": "d2",
        "method": "deliver",
        "params": {
            "kind": "refund_requested",
            "virtual_now": "2026-12-17T00:00:00Z",
            "payload": {"amount": 50}
        }
    }
    proc.stdin.write(json.dumps(deliver_req) + "\n")
    proc.stdin.flush()
    final_line = proc.stdout.readline()
    final_msg = json.loads(final_line)
    assert final_msg["id"] == "d2"
    assert final_msg["result"]["status"] == "handled"
    assert final_msg["result"]["summary"] == "no action required"
    proc.terminate()
