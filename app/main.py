import sys, json, uuid

class Engine:
    def __init__(self, policy):
        self.policy = policy
        self.idempotency_keys = set()

    def _emit_world_call(self, tool_name, arguments):
        call_id = str(uuid.uuid4())
        call_msg = {
            "id": call_id,
            "method": "world.call",
            "params": {
                "tool_name": tool_name,
                "arguments": arguments,
                "idempotency_key": str(uuid.uuid4())
            }
        }
        print(json.dumps(call_msg), flush=True)
        # wait for the response to the world.call
        line = sys.stdin.readline()
        if not line:
            raise RuntimeError("No response for world.call")
        resp = json.loads(line)
        # In a real implementation we would verify resp['id'] == call_id and check result
        return resp

    def handle_deliver(self, req_id, params):
        kind = params.get("kind")
        payload = params.get("payload", {})
        # Simple rule handling based on kind
        if kind == "hardware_request_submitted":
            amount = payload.get("amount_usd", 0)
            limit = self.policy.get("approval_limit_usd", 300)
            if amount > limit:
                # Need human approval via teamchat
                arguments = {
                    "channel": self.policy.get("approval_channel", "#it-ops"),
                    "amount_usd": amount,
                    "request_id": payload.get("request_id")
                }
                self._emit_world_call("teamchat_request_approval", arguments)
        # Other kinds could be added here (e.g., refund_requested, ticket.created, etc.)
        result = {"status": "handled", "summary": "processed"}
        return {"id": req_id, "result": result}

    def handle(self, msg):
        method = msg.get("method")
        if method == "health":
            return {"id": msg["id"], "result": {"ok": True}}
        if method == "deliver":
            return self.handle_deliver(msg["id"], msg.get("params", {}))
        # Unknown method
        return {"id": msg.get("id"), "error": {"code": -32601, "message": "Method not found"}}

def main():
    # Minimal static policy – in a real system this would be loaded from a config file or webhook
    policy = {
        "approval_limit_usd": 300,
        "approval_channel": "#it-ops"
    }
    engine = Engine(policy)
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            msg = json.loads(line)
        except Exception:
            continue
        resp = engine.handle(msg)
        if resp:
            print(json.dumps(resp), flush=True)

if __name__ == "__main__":
    main()
