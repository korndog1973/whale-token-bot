"""Independent Roach Tide direction research: public Binance spot OHLC; *never* trades."""
from __future__ import annotations
import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HOUR = 3_600_000
DAY = 24 * HOUR
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
VENUE = "Binance Spot"
ENDPOINT = "https://data-api.binance.vision/api/v3/klines"
RULE_VERSION = "tide-v1-paper-direction"
DAILY_COUNT = 90
HOURLY_COUNT = 48

def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()

def as_ms(stamp):
    t = datetime.fromisoformat(stamp.replace("Z","+00:00"))
    if t.tzinfo is None:
        raise ValueError("UTC-aware as_of required")
    return int(t.timestamp() * 1000)

@dataclass(frozen=True)
class Bar:
    start: int
    end: int  # exclusive
    o: Decimal
    h: Decimal
    l: Decimal
    c: Decimal
    def public(self):
        return {"start":utc(self.start),"end":utc(self.end),"open":str(self.o),"high":str(self.h),"low":str(self.l),"close":str(self.c),"color":"green" if self.c>self.o else "red" if self.c<self.o else "neutral"}

def closed_bars(rows, interval, cutoff, expected_count):
    """Require all exact requested completed buckets; reject gaps, malformed or duplicate bars."""
    end = (cutoff // interval) * interval
    first = end - interval * expected_count
    seen = {}
    if not isinstance(rows,list): raise ValueError("expected kline array")
    for r in rows:
        if not isinstance(r,list) or len(r)<7 or type(r[0]) is not int or type(r[6]) is not int:
            raise ValueError("invalid kline shape")
        start = r[0]
        if start%interval or r[6]!=start+interval-1: raise ValueError("unaligned interval")
        if start+interval>end: continue  # discard open/future bars
        if start<first: continue
        if start in seen: raise ValueError("duplicate kline")
        try: o,h,l,c = (Decimal(str(x)) for x in r[1:5])
        except (InvalidOperation,ValueError): raise ValueError("invalid OHLC")
        if not all(x.is_finite() and x>0 for x in (o,h,l,c)) or l>min(o,c) or h<max(o,c):
            raise ValueError("invalid OHLC")
        seen[start] = Bar(start,start+interval,o,h,l,c)
    if set(seen)!=set(range(first,end,interval)): raise ValueError("missing, stale or gapped closed candles")
    return [seen[t] for t in range(first,end,interval)]

def aggregate(hours,start,n):
    selected=[b for b in hours if start<=b.start<start+n*HOUR]
    if len(selected)!=n or [b.start for b in selected]!=list(range(start,start+n*HOUR,HOUR)):
        raise ValueError("missing aggregate component")
    return Bar(start,start+n*HOUR,selected[0].o,max(b.h for b in selected),min(b.l for b in selected),selected[-1].c)

def direction(bars):
    """Sequential confirmation, strict swings, no lookahead; latch broken structure until a new confirmed swing."""
    highs=[]; lows=[]; signature=None; invalidated=False; raw="unclear"; why="insufficient_confirmed_swings"
    for i, bar in enumerate(bars):
        if i>=2:
            left,middle,right=bars[i-2:i+1]
            if middle.h>left.h and middle.h>right.h: highs.append((middle.start,middle.h,right.end))
            if middle.l<left.l and middle.l<right.l: lows.append((middle.start,middle.l,right.end))
        if len(highs)<2 or len(lows)<2: continue
        sig=(tuple(highs[-2:]),tuple(lows[-2:]))
        if sig!=signature:
            signature=sig; invalidated=False
            if highs[-1][1]>highs[-2][1] and lows[-1][1]>lows[-2][1]: raw="rising"
            elif highs[-1][1]<highs[-2][1] and lows[-1][1]<lows[-2][1]: raw="falling"
            else: raw="unclear"
        # Boundary equality conservatively treated as unclear; not an asserted course rule.
        if raw=="rising" and bar.c<=lows[-1][1]: invalidated=True
        if raw=="falling" and bar.c>=highs[-1][1]: invalidated=True
        why="daily_close_broke_or_touched_boundary" if invalidated else ("mixed_or_equal_swings" if raw=="unclear" else "confirmed_daily_structure")
    state="unclear" if invalidated else raw
    def swings(items): return [{"start":utc(t),"price":str(p),"confirmed_at":utc(c)} for t,p,c in items[-2:]]
    return {"tide":state,"direction_filter":{"rising":"long_only","falling":"short_only","unclear":"stay_out"}[state],
            "reason":why,"last_two_swing_highs":swings(highs),"last_two_swing_lows":swings(lows),
            "latch_invalidated":invalidated,"candidate_signal":None}

def symbol_report(symbol, daily_rows, hourly_rows, cutoff):
    daily=closed_bars(daily_rows,DAY,cutoff,DAILY_COUNT)
    hourly=closed_bars(hourly_rows,HOUR,cutoff,HOURLY_COUNT)
    day_start=(cutoff//DAY)*DAY-DAY
    day_check=aggregate(hourly,day_start,24)
    if day_check!=daily[-1]: raise ValueError("1D source conflicts with 24 completed 1H candles")
    four_start=(cutoff//(4*HOUR))*4*HOUR-4*HOUR
    four=aggregate(hourly,four_start,4)
    return {"symbol":symbol,"status":"fresh","daily_count":len(daily),"hourly_count":len(hourly),
            "latest_closed":{"1D":daily[-1].public(),"4H":four.public(),"1H":hourly[-1].public()},
            **direction(daily)}

def evaluate(bundle):
    if bundle.get("venue")!=VENUE: raise ValueError("mixed or unknown market venue")
    cutoff=as_ms(bundle["as_of"]); by={}
    for packet in bundle["symbols"]:
        name=packet.get("symbol")
        if name not in SYMBOLS or name in by: raise ValueError("unknown or duplicate symbol")
        by[name]=packet
    result=[]
    for symbol in SYMBOLS:
        try:
            packet=by[symbol]
            if packet.get("feed_error"): raise ValueError("feed request failed: "+str(packet["feed_error"]))
            result.append(symbol_report(symbol,packet["daily"],packet["hourly"],cutoff))
        except (ValueError,KeyError,TypeError,InvalidOperation) as e:
            result.append({"symbol":symbol,"status":"unavailable","tide":"unclear","direction_filter":"stay_out","reason":str(e),"candidate_signal":None})
    return {"schema":1,"rule_version":RULE_VERSION,"mode":"paper_research_only","order_execution":False,
            "venue":VENUE,"source":bundle.get("source",ENDPOINT),"as_of":utc(cutoff),"hour_close":utc(cutoff//HOUR*HOUR),
            "daily_close":utc(cutoff//DAY*DAY),"symbols":result,
            "note":"Classification only; no entries, orders, positions, sizing or profitability claim. 4H and 1H context is not an entry rule."}

def get_klines(symbol,interval,count,end):
    if symbol not in SYMBOLS or interval not in ("1d","1h"): raise ValueError("invalid feed selector")
    url=ENDPOINT+"?"+urlencode({"symbol":symbol,"interval":interval,"limit":count,"endTime":end-1,"timeZone":"0"})
    with urlopen(Request(url,headers={"Accept":"application/json","User-Agent":"ChaseList-Roach-Tide-Research/1"}),timeout=15) as res:
        return json.load(res)

def live(as_of=None):
    stamp=as_of or datetime.now(timezone.utc).isoformat()
    cutoff=as_ms(stamp); packets=[]
    for symbol in SYMBOLS:
        try:
            packets.append({"symbol":symbol,"daily":get_klines(symbol,"1d",DAILY_COUNT,cutoff//DAY*DAY),
                            "hourly":get_klines(symbol,"1h",HOURLY_COUNT,cutoff//HOUR*HOUR)})
        except Exception as e:
            # No substitution, retries against rate limits, credentials or market switching.
            packets.append({"symbol":symbol,"daily":[],"hourly":[],"feed_error":type(e).__name__})
    return {"as_of":stamp,"venue":VENUE,"source":ENDPOINT,"symbols":packets}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,help="Authoritative captured kline JSON; otherwise read the public spot REST API")
    p.add_argument("--as-of",help="Timestamp for deterministic replay; default current UTC for live API")
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    result=evaluate(json.loads(a.input.read_text()) if a.input else live(a.as_of))
    encoded=json.dumps(result,indent=2,allow_nan=False)+"\n"
    if a.output:
        tmp=a.output.with_suffix(".tmp"); tmp.write_text(encoded,encoding="utf-8"); tmp.replace(a.output)
    print(encoded,end="")
    return 0 if all(x["status"]=="fresh" for x in result["symbols"]) else 2

if __name__=="__main__": raise SystemExit(main())
