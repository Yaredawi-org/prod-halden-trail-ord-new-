import json, itertools
from datetime import datetime, timezone, timedelta

class RefundBot:
    def __init__(self):
        self._cid_counter = itertools.count(1)
        self.loans = []  # list of dicts: {id, user, item, start (datetime)}
        # policy parameters
        self.standard_window_days = 14
        self.approval_limit_usd = 300.0
        self.approval_channel = "#it-ops"
        self.idempotency_required = True

    def _next_cid(self):
        return str(next(self._cid_counter))

    def _emit_world_call(self, stdin, stdout, tool_name, arguments):
        cid = self._next_cid()
        call = {
            "id": cid,
            "method": "world.call",
            "params": {
                "tool_name": tool_name,
                "arguments": arguments,
                "idempotency_key": cid if self.idempotency_required else None,
            },
        }
        stdout.write(json.dumps(call) + "\n")
        stdout.flush()
        # wait for response line from stdin
        resp_line = stdin.readline()
        if not resp_line:
            raise RuntimeError("No response received for world.call with id {}".format(cid))
        resp = json.loads(resp_line)
        # basic validation (optional)
        if resp.get("id") != cid:
            raise RuntimeError("Mismatched response id for world.call: expected {}, got {}".format(cid, resp.get("id")))
        return resp

    def handle(self, request, stdin, stdout):
        method = request.get("method")
        req_id = request.get("id")
        if method == "health":
            return {"id": req_id, "result": {"ok": True}}
        if method != "deliver":
            return {"id": req_id, "result": {"status": "rejected", "summary": "unknown method"}}
        params = request.get("params", {})
        kind = params.get("kind")
        payload = params.get("payload", {})
        virtual_now = params.get("virtual_now")
        # Helper to parse ISO datetime safely
        def parse_iso(dt_str):
            try:
                return datetime.fromisoformat(dt_str)
            except Exception:
                return datetime.now(timezone.utc)
        now = parse_iso(virtual_now) if virtual_now else datetime.now(timezone.utc)
        if kind == "schedule.overdue_check":
            overdue = []
            for loan in self.loans:
                age = now - loan["start"]
                if age > timedelta(days=self.standard_window_days):
                    overdue.append(loan)
            for loan in overdue:
                msg = f"Overdue loan {loan['id']} for user {loan['user']} (item {loan['item']})"
                self._emit_world_call(stdin, stdout, "teamchat_post", {"channel": self.approval_channel, "message": msg})
            return {"id": req_id, "result": {"status": "handled", "summary": "overdue check completed"}}
        if kind == "ticket.created":
            amount = payload.get("amount", 0)
            request_id = payload.get("request_id", self._next_cid())
            user = payload.get("user", "unknown")
            item = payload.get("item", "unknown")
            if amount > self.approval_limit_usd:
                args = {"channel": self.approval_channel, "request_id": request_id, "amount": amount, "user": user, "item": item}
                self._emit_world_call(stdin, stdout, "teamchat_request_approval", args)
                return {"id": req_id, "result": {"status": "deferred", "summary": "awaiting approval"}}
            # auto‑approve and assign loan
            loan = {"id": request_id, "user": user, "item": item, "start": datetime.now(timezone.utc)}
            self.loans.append(loan)
            self._emit_world_call(stdin, stdout, "assets_assign_loan", {"loan_id": request_id})
            return {"id": req_id, "result": {"status": "handled", "summary": "loan assigned automatically"}}
        if kind == "approval.decided":
            decision = payload.get("decision")
            request_id = payload.get("request_id")
            user = payload.get("user", "unknown")
            item = payload.get("item", "unknown")
            if decision == "approved":
                loan = {"id": request_id, "user": user, "item": item, "start": datetime.now(timezone.utc)}
                self.loans.append(loan)
                self._emit_world_call(stdin, stdout, "assets_assign_loan", {"loan_id": request_id})
                return {"id": req_id, "result": {"status": "handled", "summary": "approval granted, loan assigned"}}
            else:
                return {"id": req_id, "result": {"status": "rejected", "summary": "approval denied"}}
        # default fallback
        return {"id": req_id, "result": {"status": "handled", "summary": f"unimplemented kind {kind}"}}
