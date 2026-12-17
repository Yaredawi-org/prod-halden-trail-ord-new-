import sys, json, datetime

def load_policy():
    with open('policy.json') as f:
        return json.load(f)

policy = load_policy()

def is_seasonal_exception(date):
    se = policy['refund']['seasonal_exceptions'].get('holiday_season')
    if se:
        start = datetime.datetime.strptime(se['start'], '%Y-%m-%d').date()
        end = datetime.datetime.strptime(se['end'], '%Y-%m-%d').date()
        if start <= date <= end:
            return se['max_amount']
    return None

def handle_deliver(req):
    params = req.get('params', {})
    kind = params.get('kind')
    virtual_now = params.get('virtual_now')
    payload = params.get('payload', {})
    status = 'handled'
    summary = 'no action'
    if kind == 'refund_requested':
        amount = payload.get('amount', 0)
        category = payload.get('category', '')
        now = datetime.datetime.strptime(virtual_now, '%Y-%m-%d').date() if virtual_now else datetime.date.today()
        max_amount = policy['refund']['max_amount']
        seasonal_max = is_seasonal_exception(now)
        if seasonal_max is not None:
            max_amount = seasonal_max
        prohibited = set(policy['refund']['prohibited_categories'])
        if category in prohibited or amount > max_amount:
            summary = f'Escalated refund {amount} {category}'
        else:
            call_id = f'call-{req["id"]}'
            call_msg = {
                "id": call_id,
                "method": "world.call",
                "params": {
                    "tool_name": "helpdesk_reply",
                    "arguments": {
                        "ticket_id": payload.get('ticket_id'),
                        "message": f'Approved refund of ${amount}.',
                        "idempotency_key": payload.get('idempotency_key')
                    },
                    "idempotency_key": payload.get('idempotency_key')
                }
            }
            print(json.dumps(call_msg), flush=True)
            # read the response to the world.call
            sys.stdin.readline()
            summary = f'Approved refund {amount}'
    response = {"id": req["id"], "result": {"status": status, "summary": summary}}
    print(json.dumps(response), flush=True)

def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        method = req.get('method')
        if method == 'health':
            resp = {"id": req["id"], "result": {"ok": True}}
            print(json.dumps(resp), flush=True)
        elif method == 'deliver':
            handle_deliver(req)
        else:
            resp = {"id": req.get('id'), "error": {"code": -32601, "message": "Method not found"}}
            print(json.dumps(resp), flush=True)

if __name__ == '__main__':
    main()
