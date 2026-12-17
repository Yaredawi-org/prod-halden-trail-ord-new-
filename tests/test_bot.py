import subprocess, json, sys

def run_bot():
    # Start the bot process
    return subprocess.Popen([sys.executable, 'bot.py'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

def send_request(proc, request):
    proc.stdin.write(json.dumps(request) + '\n')
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())

def test_health():
    proc = run_bot()
    resp = send_request(proc, {'id': '1', 'method': 'health', 'params': {}})
    assert resp['result']['ok'] is True
    proc.terminate()

def test_hardware_approval_flow():
    proc = run_bot()
    # Perform a health check first
    send_request(proc, {'id': 'h', 'method': 'health', 'params': {}})
    # Send a deliver request that requires approval
    deliver_req = {
        'id': 'd1',
        'method': 'deliver',
        'params': {
            'kind': 'hardware_request_submitted',
            'virtual_now': '2023-01-01T00:00:00Z',
            'payload': {'amount': 500, 'request_id': 'req123'}
        }
    }
    proc.stdin.write(json.dumps(deliver_req) + '\n')
    proc.stdin.flush()
    # The bot should emit a world.call request
    world_call_line = proc.stdout.readline()
    world_call = json.loads(world_call_line)
    assert world_call['method'] == 'world.call'
    # Respond to the world.call so the bot can continue
    proc.stdin.write(json.dumps({'id': world_call['id'], 'result': {'ok': True}}) + '\n')
    proc.stdin.flush()
    # Now read the final deliver response
    final_resp = json.loads(proc.stdout.readline())
    assert final_resp['id'] == 'd1'
    assert final_resp['result']['status'] == 'handled'
    proc.terminate()

def test_simple_deliver():
    proc = run_bot()
    send_request(proc, {'id': 'h', 'method': 'health', 'params': {}})
    deliver_req = {
        'id': 'd2',
        'method': 'deliver',
        'params': {
            'kind': 'refund_requested',
            'virtual_now': '2023-01-01T00:00:00Z',
            'payload': {'amount': 50}
        }
    }
    resp = send_request(proc, deliver_req)
    assert resp['result']['status'] == 'handled'
    proc.terminate()
