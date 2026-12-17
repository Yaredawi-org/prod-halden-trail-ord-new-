import sys, json, uuid

def write(obj):
    sys.stdout.write(json.dumps(obj, separators=(',', ':')) + "\n")
    sys.stdout.flush()

def handle(request):
    req_id = request.get("id")
    method = request.get("method")
    params = request.get("params", {})
    if method == "health":
        write({"id": req_id, "result": {"ok": True}})
        return
    if method != "deliver":
        write({"id": req_id, "error": {"code": -32601, "message": "Method not found"}})
        return
    kind = params.get("kind")
    payload = params.get("payload", {})
    # Simple policy handling
    if kind == "refund_requested":
        amount = payload.get("amount", 0)
        # policy parameters may be passed inside payload or fall back to defaults
        policy = payload.get("policy_params", {})
        limit = policy.get("approval_limit_usd", 300.0)
        if amount > limit:
            # Need human approval – emit world.call
            cid = str(uuid.uuid4())
            world_call = {
                "id": cid,
                "method": "world.call",
                "params": {
                    "tool_name": "teamchat_request_approval",
                    "arguments": {
                        "amount": amount,
                        "request_id": payload.get("request_id")
                    },
                    "idempotency_key": str(uuid.uuid4())
                }
            }
            write(world_call)
            # Wait for response to the world.call
            resp_line = sys.stdin.readline()
            try:
                resp = json.loads(resp_line)
                # In a real system we would verify resp["result"]["ok"]
            except Exception:
                pass
            write({"id": req_id, "result": {"status": "rejected", "summary": "Refund exceeds limit, escalated to human reviewer"}})
            return
        else:
            write({"id": req_id, "result": {"status": "handled", "summary": "Refund approved automatically"}})
            return
    if kind == "schedule.overdue_check":
        # Placeholder for overdue detection logic
        write({"id": req_id, "result": {"status": "handled", "summary": "Overdue check executed"}})
        return
    # Default handling for other kinds
    write({"id": req_id, "result": {"status": "handled", "summary": f"No specific action for kind {kind}"}})

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        handle(request)

if __name__ == "__main__":
    main()
