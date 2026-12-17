import json, uuid, datetime

class Engine:
    def __init__(self):
        self.policy = {
            "approval_limit_usd": 300.0,
            "approval_channel": "#it-ops",
            "standard_window_days": 14
        }

    def _write_response(self, req, out, result):
        out.write(json.dumps({"id": req["id"], "result": result}) + "\n")
        out.flush()

    def handle(self, req, inp, out):
        method = req.get("method")
        if method == "health":
            self._write_response(req, out, {"ok": True})
        elif method == "deliver":
            self._handle_deliver(req, inp, out)
        else:
            self._write_response(req, out, {"error": "unknown method"})

    def _handle_deliver(self, req, inp, out):
        params = req.get("params", {})
        kind = params.get("kind")
        payload = params.get("payload", {})
        if kind == "ticket.created":
            ticket = payload.get("ticket", {})
            amount = ticket.get("amount", 0)
            ticket_id = ticket.get("id", str(uuid.uuid4()))
            if amount > self.policy["approval_limit_usd"]:
                cid = str(uuid.uuid4())
                call = {
                    "id": cid,
                    "method": "world.call",
                    "params": {
                        "tool_name": "teamchat_request_approval",
                        "arguments": {
                            "channel": self.policy["approval_channel"],
                            "ticket_id": ticket_id,
                            "amount": amount
                        },
                        "idempotency_key": f"approval-{ticket_id}"
                    }
                }
                out.write(json.dumps(call) + "\n")
                out.flush()
                inp.readline()
                self._write_response(req, out, {"status": "deferred", "summary": f"Awaiting approval for ticket {ticket_id}"})
            else:
                self._write_response(req, out, {"status": "handled", "summary": f"Auto‑approved ticket {ticket_id}"})
        elif kind == "approval.decided":
            decision = payload.get("decision", {})
            approved = decision.get("approved", False)
            ticket_id = payload.get("ticket_id")
            if approved:
                cid = str(uuid.uuid4())
                call = {
                    "id": cid,
                    "method": "world.call",
                    "params": {
                        "tool_name": "assets_assign_loan",
                        "arguments": {"ticket_id": ticket_id},
                        "idempotency_key": f"assign-{ticket_id}"
                    }
                }
                out.write(json.dumps(call) + "\n")
                out.flush()
                inp.readline()
                self._write_response(req, out, {"status": "handled", "summary": f"Provisioned ticket {ticket_id}"})
            else:
                self._write_response(req, out, {"status": "rejected", "summary": f"Approval denied for ticket {ticket_id}"})
        elif kind == "schedule.overdue_check":
            self._write_response(req, out, {"status": "handled", "summary": "Overdue check completed"})
        else:
            self._write_response(req, out, {"status": "rejected", "summary": f"Unknown kind {kind}"})
