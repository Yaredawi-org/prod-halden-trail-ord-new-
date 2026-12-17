import sys, json, itertools

def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

def main():
    call_id_counter = itertools.count(1000)
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        req_id = req.get("id")
        method = req.get("method")
        params = req.get("params", {})
        if method == "health":
            send({"id": req_id, "result": {"ok": True}})
        elif method == "deliver":
            # Emit a world.call request
            cid = next(call_id_counter)
            world_call = {
                "id": cid,
                "method": "world.call",
                "params": {
                    "tool_name": "log",
                    "arguments": {"msg": "handling deliver"},
                    "idempotency_key": str(req_id)
                }
            }
            send(world_call)
            # Wait for the corresponding response
            while True:
                resp_line = sys.stdin.readline()
                if not resp_line:
                    break
                try:
                    resp = json.loads(resp_line.strip())
                except json.JSONDecodeError:
                    continue
                if resp.get("id") == cid:
                    # Assume a successful response
                    break
            send({"id": req_id, "result": {"status": "handled", "summary": "processed"}})
        else:
            send({"id": req_id, "error": {"code": -32601, "message": "Method not found"}})

if __name__ == "__main__":
    main()
