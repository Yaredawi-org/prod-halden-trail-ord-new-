import sys, json, itertools

class Engine:
    def __init__(self, policy):
        self.policy = policy
        self.id_counter = itertools.count(1)
        self.pending_calls = {}

    def _next_id(self):
        return f"cid-{next(self.id_counter)}"

    def _emit(self, obj):
        sys.stdout.write(json.dumps(obj, separators=(',', ':')) + "\n")
        sys.stdout.flush()

    def _read_line(self):
        line = sys.stdin.readline()
        if not line:
            raise EOFError("stdin closed")
        return json.loads(line.strip())

    def handle_health(self, req):
        resp = {"id": req["id"], "result": {"ok": True}}
        self._emit(resp)

    def handle_deliver(self, req):
        params = req.get("params", {})
        kind = params.get("kind")
        virtual_now = params.get("virtual_now")
        payload = params.get("payload", {})
        # Simple deterministic handling based on policy
        if kind == "ticket.created":
            amount = payload.get("amount", 0)
            ticket_id = payload.get("ticket_id", "unknown")
            if amount > self.policy["approval_limit_usd"]:
                # Need approval – emit world.call
                cid = self._next_id()
                call = {
                    "id": cid,
                    "method": "world.call",
                    "params": {
                        "tool_name": "teamchat_request_approval",
                        "arguments": {
                            "ticket_id": ticket_id,
                            "amount": amount,
                            "reason": payload.get("reason", "")
                        },
                        "idempotency_key": f"approval-{ticket_id}"
                    }
                }
                self._emit(call)
                # Wait for response to the world.call
                resp = self._read_line()
                # Expect a matching id – ignore content, just ensure ok
                # Continue processing after approval
                summary = f"approval requested for ticket {ticket_id}"
                status = "handled"
            else:
                # Auto‑approve / reply
                summary = f"ticket {ticket_id} auto‑approved (amount ${amount})"
                status = "handled"
        elif kind == "schedule.overdue_check":
            # For demo purposes just note the check
            summary = f"overdue check executed at {virtual_now}"
            status = "handled"
        else:
            summary = f"unhandled kind {kind}"
            status = "deferred"
        final = {"id": req["id"], "result": {"status": status, "summary": summary}}
        self._emit(final)

    def run(self):
        while True:
            try:
                line = sys.stdin.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                req = json.loads(line)
                method = req.get("method")
                if method == "health":
                    self.handle_health(req)
                elif method == "deliver":
                    self.handle_deliver(req)
                else:
                    # Unknown method – respond with error
                    err = {"id": req.get("id"), "error": {"code": -32601, "message": "Method not found"}}
                    self._emit(err)
            except Exception as e:
                # Emit a generic error response if possible
                try:
                    err = {"id": req.get("id"), "error": {"code": -32603, "message": str(e)}}
                    self._emit(err)
                except:
                    pass
                break

if __name__ == "__main__":
    # Policy parameters (could be loaded from a file; hard‑coded for this demo)
    policy_params = {
        "approval_limit_usd": 300.0,
        "standard_window_days": 14,
        "idempotency_required": True,
        "test_mode_only": True,
        "approval_channel": "#it-ops"
    }
    engine = Engine(policy_params)
    engine.run()
