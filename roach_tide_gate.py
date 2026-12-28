"""Prospective Roach Tide paper admission comparison; no orders or baseline changes."""
import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from decimal import Decimal
from collections import Counter, defaultdict
from math import isfinite, isclose
from paper_phase5 import FEE

ASSETS = {f"crypto:Kraken:{coin}:USD":f"{coin}USDT" for coin in ("BTC","ETH","SOL")}
VERSION = "roach-tide-gate-v1"
def ts(s):
    d=datetime.fromisoformat(s.replace("Z","+00:00"))
    if d.tzinfo is None: raise ValueError("timezone required")
    return d.astimezone(timezone.utc)

def context(feed, asset, at):
    symbol=ASSETS.get(asset)
    if not symbol: return {"state":"outside_scope","reason":"no verified comparable Binance Spot feed"}
    missing={"state":"stay_out","reason":"unavailable_or_stale","symbol":symbol}
    try:
        at=ts(at); observed=ts(feed["as_of"])
        if (feed["rule_version"]!="tide-v1-paper-direction" or feed["mode"]!="paper_research_only"
            or feed["order_execution"] is not False or feed["venue"]!="Binance Spot"
            or not timedelta(0)<=at-observed<=timedelta(minutes=90)):
            return missing
        hour=ts(feed["hour_close"]); day=ts(feed["daily_close"])
        expected_hour=observed.replace(minute=0,second=0,microsecond=0)
        expected_day=observed.replace(hour=0,minute=0,second=0,microsecond=0)
        four=expected_hour.replace(hour=expected_hour.hour//4*4)
        if hour!=expected_hour or day!=expected_day or day!=at.replace(hour=0,minute=0,second=0,microsecond=0):
            return missing
        if not timedelta(0)<=at-hour<=timedelta(minutes=90): return missing
        matching=[x for x in feed["symbols"] if x["symbol"]==symbol]
        if len(matching)!=1: return missing
        row=matching[0]
        if row["status"]!="fresh" or row["daily_count"]!=90 or row["hourly_count"]!=48: return missing
        bars={}
        for k,end,duration in (("1D",day,24),("4H",four,4),("1H",hour,1)):
            b=row["latest_closed"][k]
            if ts(b["end"])!=end or ts(b["start"])!=end-timedelta(hours=duration): return missing
            o,h,l,c=[Decimal(b[z]) for z in ("open","high","low","close")]
            if not all(v.is_finite() and v>0 for v in (o,h,l,c)) or l>min(o,c) or h<max(o,c): return missing
            color="green" if c>o else "red" if c<o else "neutral"
            if color!=b["color"]: return missing
            bars[k]=dict(b)
        tide=row["tide"]; state={"rising":"long_only","falling":"short_only","unclear":"stay_out"}[tide]
        if row["direction_filter"]!=state or (row["latch_invalidated"] and tide!="unclear"): return missing
        return {"state":state,"symbol":symbol,"tide":tide,"observed_at":observed.isoformat(),
                "hour_close":hour.isoformat(),"closed_context":bars,"reason":row["reason"],
                "venue":"Binance Spot","comparison_asset":asset}
    except (KeyError,TypeError,ValueError,AttributeError,ArithmeticError): return missing

def run(study, whale, snapshot, feed, now):
    if snapshot["mode"]!="research_only" or snapshot["order_execution"] is not False:
        raise ValueError("paper only")
    if not study:
        study.update(version=VERSION,mode="paper_research_only",order_execution=False,
                     started=now,signals={})
    if study.get("version")!=VERSION or study.get("mode")!="paper_research_only" or study.get("order_execution") is not False:
        raise ValueError("invalid study")
    generated=snapshot["generated_at"]
    start=ts(study["started"]); decision=ts(generated)
    if decision>ts(now): raise ValueError("future snapshot")
    # Never retroactively assign a gate to an earlier admission or a later feed.
    if decision>=start and (not study.get("last_scan") or decision>ts(study["last_scan"])):
        for trade in whale["trades"]:
            if trade["asset"] not in ASSETS or ts(trade["signal_time"])!=decision: continue
            if trade["side"] not in ("LONG","SHORT"): continue
            key=trade["asset"]+"|"+trade["signal_time"]
            c=context(feed,trade["asset"],generated)
            allowed=c["state"]=={"LONG":"long_only","SHORT":"short_only"}[trade["side"]]
            study["signals"].setdefault(key,dict(c,allowed=allowed,side=trade["side"],signal_time=generated))
        study["last_scan"]=generated
    groups=defaultdict(list)
    for event in whale["events"]:
        groups[event["asset"]+"|"+event["signal_time"]].append(event)
    counts=Counter(); net={"baseline":0.0,"tide":0.0}; flows={"baseline":defaultdict(float),"tide":defaultdict(float)}
    for trade in whale["trades"]:
        key=trade["asset"]+"|"+trade["signal_time"]; c=study["signals"].get(key)
        if not c: continue
        counts["aligned" if c["allowed"] else "blocked"]+=1
        counts["state_"+c["state"]]+=1
        if trade["status"] in ("pending","open"):
            counts["active_aligned" if c["allowed"] else "active_blocked"]+=1
        if trade["status"]!="closed": continue
        events=groups.get(key,[])
        if not events or events[0]["kind"]!="ENTRY" or not all(isfinite(e["net"]) for e in events) or not isclose(sum(e["net"] for e in events),trade["net"],abs_tol=1e-8):
            counts["excluded"]+=1;continue
        counts["matched_closed"]+=1
        counts["tide_closed" if c["allowed"] else "blocked_closed"]+=1
        for e in events:
            net["baseline"]+=e["net"];flows["baseline"][e["bar_end"]]+=e["net"]
            if c["allowed"]: net["tide"]+=e["net"];flows["tide"][e["bar_end"]]+=e["net"]
    def dd(f):
        total=peak=loss=0.
        for key in sorted(f):
            total+=f[key];peak=max(peak,total);loss=max(loss,peak-total)
        return loss
    study["report"]={"counts":dict(counts),"fixed_fill_net":net,"realized_drawdown":{k:dd(v) for k,v in flows.items()},
                     "note":"Only prospectively recorded accepted BTC/ETH/SOL Whale paper signals, same fills and fees; no replacement trades or live orders. 4H/1H context, not a new entry trigger."}
    study["current_context"]={a:context(feed,a,now) for a in ASSETS}
    study["as_of"]=now
    return study

def main():
    p=argparse.ArgumentParser();p.add_argument("--whale",default="paper-ledger.json");p.add_argument("--snapshot",default="scan-results.json");p.add_argument("--tide",default="tide-latest.json");p.add_argument("--study",default="roach-tide-study.json")
    a=p.parse_args(); path=Path(a.study)
    def load(path): return json.loads(Path(path).read_text())
    try: feed=load(a.tide)
    except (OSError,ValueError): feed={}
    study=load(path) if path.exists() else {}
    result=run(study,load(a.whale),load(a.snapshot),feed,datetime.now(timezone.utc).isoformat())
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n");tmp.replace(path)
    print(json.dumps(result["report"],allow_nan=False))
if __name__=="__main__": main()
