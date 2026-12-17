import sys, json, uuid

# Policy parameters (test mode)
POLICY = {
    "approval_limit_usd": 300.0,
    "idempotency_key_required": True,
    "reply_signature": "auto‑refund‑bot"
}

def write_json(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

def read_json():
    line = sys.stdin.readline()
    if not line:
        return None
    return json.loads(line.strip())

def handle_health(req):
    resp = {"id": req["id"], "result": {"ok": True}}
    write_json(resp)

def handle_deliver(req):
    req_id = req["id"]
    params = req.get("params", {})
    kind = params.get("kind", "")
    payload = params.get("payload", {})
    # Example: hardware request that exceeds approval limit triggers a world.call
    if kind == "hardware_request_submitted" and payload.get("amount", 0) > POLICY["approval_limit_usd"]:
        # Emit world.call for approval
        cid = f"cid-{uuid.uuid4().hex}"
        world_call = {
            "id": cid,
            "method": "world.call",
            "params": {
                "tool_name": "teamchat_request_approval",
                "arguments": payload,
                "idempotency_key": payload.get("idempotency_key", str(uuid.uuid4()))
            }
        }
        write_json(world_call)
        # Wait for response to the world.call
        resp = read_json()
        # Simple validation – if not ok, we treat as rejected
        approved = resp and resp.get("result", {}).get("ok") is True
        status = "handled" if approved else "rejected"
        summary = "approval obtained" if approved else "approval denied"
    else:
        status = "handled"
        summary = "no action required"
    final_resp = {"id": req_id, "result": {"status": status, "summary": summary}}
    write_json(final_resp)

def main():
    while True:
        req = read_json()
        if req is None:
            break
        method = req.get("method")
        if method == "health":
            handle_health(req)
        elif method == "deliver":
            handle_deliver(req)
        else:
            # Unknown method – respond with error
            err = {"id": req.get("id"), "error": {"code": -32601, "message": "Method not found"}}
            write_json(err)

if __name__ == "__main__":
    main()
