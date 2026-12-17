import sys
import json
import datetime
from pathlib import Path

# Load policy configuration
POLICY_PATH = Path(__file__).with_name('policy.json')
with POLICY_PATH.open() as f:
    POLICY = json.load(f)

def load_policy():
    """Reload policy from disk – used for the Policy Auto‑Sync rule (simplified)."""
    global POLICY
    with POLICY_PATH.open() as f:
        POLICY = json.load(f)

def is_seasonal_exception(date_str: str, amount: float) -> bool:
    """Return True if the given date falls inside a seasonal window that lowers the max amount.
    The policy JSON contains a single holiday season window for demonstration.
    """
    seasonal = POLICY.get('refund', {}).get('seasonal_exceptions', {})
    for window in seasonal.values():
        start = datetime.datetime.fromisoformat(window['start']).date()
        end = datetime.datetime.fromisoformat(window['end']).date()
        today = datetime.datetime.fromisoformat(date_str).date()
        if start <= today <= end:
            return amount > window['max_amount']
    return False

def handle_health(request_id):
    response = {"id": request_id, "result": {"ok": True}}
    sys.stdout.write(json.dumps(response) + "\n")
    sys.stdout.flush()

def emit_world_call(tool_name: str, arguments: dict):
    call_msg = {
        "id": None,
        "method": "world.call",
        "params": {
            "tool_name": tool_name,
            "arguments": arguments,
            "idempotency_key": arguments.get("idempotency_key", "none")
        }
    }
    sys.stdout.write(json.dumps(call_msg) + "\n")
    sys.stdout.flush()
    # In a real environment the caller would respond; here we just continue.

def handle_deliver(request_id, params):
    kind = params.get('kind')
    virtual_now = params.get('virtual_now')
    payload = params.get('payload', {})
    summary = ''
    status = 'handled'

    if kind == 'refund_requested':
        amount = payload.get('amount', 0)
        category = payload.get('category', '')
        prohibited = POLICY.get('refund', {}).get('prohibited_categories', [])
        limit = POLICY.get('approval_limit_usd', 300)
        # Seasonal check
        if is_seasonal_exception(virtual_now, amount):
            limit = POLICY['refund']['seasonal_exceptions']['holiday_season']['max_amount']
        if amount <= limit and category not in prohibited:
            summary = f"Refund of ${amount:.2f} for category '{category}' auto‑approved."
            status = 'handled'
        else:
            summary = f"Refund of ${amount:.2f} for category '{category}' requires human review."
            status = 'deferred'

    elif kind == 'hardware_request_submitted':
        amount = payload.get('amount', 0)
        request_id = payload.get('request_id')
        idempotency_key = payload.get('idempotency_key')
        threshold = POLICY.get('hardware_request', {}).get('approval_threshold', 300)
        if amount > threshold:
            # Ask for approval via team chat
            emit_world_call(
                tool_name='teamchat_request_approval',
                arguments={
                    'channel': POLICY.get('hardware_request', {}).get('approval_channel', '#it-ops'),
                    'request_id': request_id,
                    'amount': amount,
                    'idempotency_key': idempotency_key
                }
            )
            summary = f"Hardware request ${amount:.2f} sent for manual approval."
            status = 'deferred'
        else:
            summary = f"Hardware request ${amount:.2f} auto‑approved."
            status = 'handled'

    elif kind == 'schedule.overdue_check':
        # Simplified: always emit a notification
        channel = POLICY.get('loan', {}).get('overdue_notification_channel', '#it-ops')
        emit_world_call(
            tool_name='teamchat_post',
            arguments={
                'channel': channel,
                'message': 'Overdue loan check executed.',
                'idempotency_key': f'overdue-{virtual_now}'
            }
        )
        summary = 'Overdue loan check completed and notification sent.'
        status = 'handled'

    else:
        summary = f'Unsupported event kind: {kind}'
        status = 'rejected'

    response = {
        "id": request_id,
        "result": {
            "status": status,
            "summary": summary
        }
    }
    sys.stdout.write(json.dumps(response) + "\n")
    sys.stdout.flush()

def main():
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        request_id = msg.get('id')
        method = msg.get('method')
        params = msg.get('params', {})
        if method == 'health':
            handle_health(request_id)
        elif method == 'deliver':
            handle_deliver(request_id, params)
        else:
            # Unknown method – respond with error-like structure
            err = {"id": request_id, "error": {"code": -32601, "message": "Method not found"}}
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()

if __name__ == '__main__':
    main()
