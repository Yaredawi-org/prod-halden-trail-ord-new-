import sys, json, uuid

def send_response(resp):
    sys.stdout.write(json.dumps(resp) + "\n")
    sys.stdout.flush()

def handle_health(req_id):
    send_response({"id": req_id, "result": {"ok": True}})

def handle_deliver(req_id, params):
    kind = params.get("kind")
    virtual_now = params.get("virtual_now")
    payload = params.get("payload", {})
    # If payload signals a world call, emit it and wait for response
    if payload.get("trigger_world"):
        call_id = str(uuid.uuid4())
        world_msg = {
            "id": call_id,
            "method": "world.call",
            "params": {
                "tool_name": "mock_tool",
                "arguments": payload,
                "idempotency_key": str(uuid.uuid4())
            }
        }
        send_response(world_msg)
        # Wait for the world call response
        while True:
            line = sys.stdin.readline()
            if not line:
                break
            line = line.strip()
            if not line:
                continue
            try:
                resp = json.loads(line)
            except Exception:
                continue
            if resp.get("id") == call_id:
                # Assume ok response; ignore content
                break
    # Final deliver response
    result = {
        "status": "handled",
        "summary": f"Processed {kind} at {virtual_now}"
    }
    send_response({"id": req_id, "result": result})

def main():
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        req_id = req.get("id")
        method = req.get("method")
        params = req.get("params", {})
        if method == "health":
            handle_health(req_id)
        elif method == "deliver":
            handle_deliver(req_id, params)
        else:
            # Unknown method – respond with error
            send_response({"id": req_id, "error": {"code": -32601, "message": "Method not found"}})

if __name__ == "__main__":
    main()
