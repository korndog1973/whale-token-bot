"""Private Roach wallet observer: native SOL only, no transaction capability."""
import json, sys, datetime, urllib.request, decimal, os, tempfile
URL="https://api.mainnet.solana.com"
BASE58=set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
def observe(address):
    if not 32<=len(address)<=44 or any(c not in BASE58 for c in address):
        raise ValueError("invalid public address")
    payload={"jsonrpc":"2.0","id":1,"method":"getBalance","params":[address,{"commitment":"finalized"}]}
    with urllib.request.urlopen(urllib.request.Request(URL,data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"}),timeout=15) as r:
        if r.geturl().rstrip("/")!=URL: raise ValueError("unexpected RPC redirect")
        raw=r.read(32769)
    if len(raw)>32768:raise ValueError("oversize RPC response")
    return parse(json.loads(raw))
def parse(j):
    if j.get("id")!=1 or "error" in j:raise ValueError("RPC error")
    value=j["result"]["value"]; slot=j["result"]["context"]["slot"]
    if type(value) is not int or value<0 or type(slot) is not int or slot<=0:
        raise ValueError("invalid balance")
    return {"schema":1,"bot":"Roach","mode":"wallet_observer_read_only","order_execution":False,
            "chain":"Solana mainnet","asset":"SOL","commitment":"finalized","slot":slot,
            "lamports":value,"sol":format(decimal.Decimal(value)/decimal.Decimal(10**9),"f"),
            "as_of":datetime.datetime.now(datetime.timezone.utc).isoformat(),"status":"verified",
            "note":"Real external wallet balance, not paper equity, spend authorization, or proof of profit."}
def write_atomic(path, data):
    d=os.path.dirname(os.path.abspath(path)); fd,tmp=tempfile.mkstemp(dir=d)
    try:
        with os.fdopen(fd,"w") as f:json.dump(data,f,indent=2);f.write("\n")
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
if __name__=="__main__":
    address=sys.stdin.readline().strip()
    try:
        out=observe(address)
    except Exception:
        out={"schema":1,"bot":"Roach","mode":"wallet_observer_read_only","order_execution":False,"status":"unavailable","as_of":datetime.datetime.now(datetime.timezone.utc).isoformat(),"note":"RPC failed or invalid response; do not infer zero or reuse a stale balance."}
    write_atomic("roach-wallet-status.json",out)
    print(json.dumps(out,indent=2))
    if out["status"]!="verified":raise SystemExit(1)
