import sys, json, subprocess, pathlib
import pytest

@pytest.fixture(scope="module")
def proc(tmp_path_factory):
    # Ensure the repository root is on PYTHONPATH
    repo_root = pathlib.Path(__file__).parent
    env = {**dict(**os.environ), "PYTHONPATH": str(repo_root)}
    p = subprocess.Popen(
        [sys.executable, "-u", "main.py"],
        cwd=repo_root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        env=env,
    )
    yield p
    p.terminate()
    p.wait(timeout=5)

def read_json_line(pipe):
    line = pipe.readline()
    assert line, "No line received from subprocess"
    return json.loads(line.strip())

def test_health_and_deliver(proc):
    # Send health request
    health_req = {"id": 1, "method": "health", "params": {}}
    proc.stdin.write(json.dumps(health_req) + "\n")
    proc.stdin.flush()
    health_resp = read_json_line(proc.stdout)
    assert health_resp["id"] == 1
    assert health_resp["result"]["ok"] is True

    # Send deliver request
    deliver_req = {
        "id": 2,
        "method": "deliver",
        "params": {
            "kind": "refund_requested",
            "virtual_now": "2023-01-01T00:00:00Z",
            "payload": {}
        }
    }
    proc.stdin.write(json.dumps(deliver_req) + "\n")
    proc.stdin.flush()

    # Expect a world.call emission
    world_call = read_json_line(proc.stdout)
    assert world_call["method"] == "world.call"
    call_id = world_call["id"]

    # Respond to the world.call
    proc.stdin.write(json.dumps({"id": call_id, "result": {"ok": True}}) + "\n")
    proc.stdin.flush()

    # Final deliver response
    final_resp = read_json_line(proc.stdout)
    assert final_resp["id"] == 2
    assert final_resp["result"]["status"] == "handled"
    assert final_resp["result"]["summary"] == "processed"
