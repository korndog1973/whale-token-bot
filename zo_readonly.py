"""ZO-hosted Pyth Pro public oracle snapshot; paper research only.

No wallet, SDK execution, signing, orders, leverage, or data fallback.
Feed IDs verified against @zofai/zo-sdk 0.3.17 mainnet deployment JSON.
"""
from __future__ import annotations
import argparse, json, math, time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from urllib.request import Request, urlopen
from urllib.parse import urlencode

ENDPOINT = "https://api.zofinance.io/pyth-pro/latest-price"
FEEDS = {1:"BTC/USD", 2:"ETH/USD", 6:"SOL/USD", 11:"SUI/USD"}
MAX_AGE_SECONDS = 30
MAX_CONFIDENCE_RATIO = Decimal("0.01")

def validate(payload, now):
    if payload.get("success") is not True or not isinstance(payload.get("data"), dict):
        raise ValueError("ZO response unavailable")
    data = payload["data"]
    if not isinstance(data.get("priceFeeds"), list):
        raise ValueError("missing feed list")
    rows={}
    for f in data["priceFeeds"]:
        ident=f.get("priceFeedId")
        if ident not in FEEDS or ident in rows:
            raise ValueError("unknown or duplicate feed")
        try:
            p=Decimal(str(f["price"])); exp=int(f["exponent"])
            if not -18 <= exp <= 0: raise ValueError("invalid exponent")
            conf=Decimal(str(f["confidence"])); usd=Decimal(str(f["priceUsd"]))
            if not all(x.is_finite() for x in (p,conf,usd)) or p<=0 or conf<0 or usd<=0:
                raise ValueError("invalid price")
            derived=p * Decimal(10)**exp
            if abs(usd-derived)>derived*Decimal("0.00000001"):
                raise ValueError("inconsistent scaled price")
            timestamp=int(f["feedUpdateTimestamp"])/1_000_000
            age=now-timestamp
            if age < -2 or age>MAX_AGE_SECONDS: raise ValueError("stale or future quote")
            if conf/p>MAX_CONFIDENCE_RATIO: raise ValueError("wide confidence interval")
        except (KeyError, InvalidOperation, TypeError, OverflowError) as e:
            raise ValueError("invalid quote") from e
        rows[ident]={"symbol":FEEDS[ident],"price_usd":str(derived),
                     "confidence_ratio":str(conf/p),"publish_time":datetime.fromtimestamp(timestamp,timezone.utc).isoformat(),
                     "age_seconds":round(age,3)}
    if set(rows)!=set(FEEDS): raise ValueError("incomplete feed coverage")
    return {"mode":"paper_research_only","order_execution":False,
            "source":"ZO-hosted Pyth Pro public oracle (not executable fill)",
            "as_of":datetime.fromtimestamp(now,timezone.utc).isoformat(),
            "quotes":[rows[k] for k in FEEDS], "status":"fresh",
            "note":"A point-in-time oracle snapshot; no OHLC candles, funding, fees or order execution."}

def fetch():
    url=ENDPOINT+"?"+urlencode({"priceFeedIds":",".join(map(str,FEEDS)),"channel":"fixed_rate@1000ms"})
    with urlopen(Request(url,headers={"Accept":"application/json","User-Agent":"paper-research/1.0"}),timeout=12) as response:
        if response.geturl().split("?")[0]!=ENDPOINT:
            raise ValueError("unexpected redirect")
        raw=response.read(128_001)
        if len(raw)>128_000: raise ValueError("response too large")
    return validate(json.loads(raw),time.time())

if __name__=="__main__":
    try:
        print(json.dumps(fetch(),indent=2))
    except Exception as e:
        print(json.dumps({"mode":"paper_research_only","order_execution":False,
                          "status":"unavailable","reason":str(e)[:180],"quotes":[]}))
        raise SystemExit(1)
