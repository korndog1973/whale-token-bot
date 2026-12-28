"""Paper ledger diagnostic; no order execution, no retroactive decisions."""
import argparse,json,math,statistics as st
from datetime import datetime,timezone,timedelta
from pathlib import Path
from collections import defaultdict

def audit(ledger,macro=None,as_of=None):
    groups=defaultdict(list)
    for e in ledger["events"]:groups[(e["asset"],e["signal_time"])].append(e)
    closed=[];excluded=0
    for trade in ledger["trades"]:
        if trade["status"]!="closed":continue
        es=groups[(trade["asset"],trade["signal_time"])]
        if not es or es[0]["kind"]!="ENTRY" or not all(math.isfinite(e["net"]) and math.isfinite(e["price"]) and math.isfinite(e["quantity"]) and e["price"]>0 and e["quantity"]>0 for e in es) or not math.isclose(sum(e["net"] for e in es),trade["net"],abs_tol=1e-8):
            excluded+=1;continue
        closed.append({"asset":trade["asset"],"side":trade["side"],"end":max(e["bar_end"] for e in es),
                       "net":trade["net"],"notional":sum(e["price"]*e["quantity"] for e in es)})
    wins=[t["net"] for t in closed if t["net"]>0]
    losses=[-t["net"] for t in closed if t["net"]<0]
    aw=st.mean(wins) if wins else None;al=st.mean(losses) if losses else None
    downside=0
    # Consecutive closes ordered by timestamp; same-bar ordering is unknown so
    # use session-aggregate outcomes to avoid inventing intrabar sequence.
    timed=defaultdict(float)
    for t in closed:timed[t["end"]]+=t["net"]
    for k in sorted(timed):downside=downside+1 if timed[k]<0 else 0
    stats=ledger.get("metrics",{});dd=stats.get("realized_drawdown")
    if dd is not None and (not math.isfinite(dd) or dd<0):raise ValueError("invalid drawdown")
    # This is advisory research context only; no trade gate deployment.
    flags={"three_consecutive_losing_close_buckets":downside>=3,"realized_drawdown_ge_3_percent":dd is not None and dd>=.03}
    context={"status":"unavailable","note":"Separate macro context only; does not change Whale trades."}
    if macro is not None:
        try:
            now=as_of or datetime.now(timezone.utc)
            seen=datetime.fromisoformat(macro["as_of"])
            if (macro["version"]=="roach-cross-asset-proxy-v1" and macro["mode"]=="paper_research_only" and macro["order_execution"] is False and macro["status"]=="fresh" and timedelta(0)<=now-seen<=timedelta(hours=30)):
                context={"status":"fresh","as_of":macro["as_of"],"regime":macro["latest"]["regime"],"risk_off_40":macro["risk_off_40"],"panic_watch":macro["panic_watch"],"btc_gate_research_only":macro["btc_gate"],"note":"Visser-inspired proxy; does not change Whale or Roach trades."}
        except (KeyError,TypeError,ValueError):pass
    return {"macro_context":context,"mode":"paper_research_only","order_execution":False,"matched_closed":len(closed),"excluded":excluded,
       "wins":len(wins),"losses":len(losses),"avg_win":aw,"avg_loss_abs":al,
       "break_even_win_rate_at_observed_payoff":al/(aw+al) if aw and al else None,
       "profit_factor":sum(wins)/sum(losses) if losses else None,
       "closed_net":sum(t["net"] for t in closed),
       "extra_cost_stress":[{"incremental_bps_per_fill":bp,"closed_net":sum(t["net"]-t["notional"]*bp/10000 for t in closed)} for bp in (0,10,25)],
       "realized_drawdown":dd,"guard_research_flags":flags,"current_losing_close_buckets":downside,
       "notes":"Paper costs already in ledger; stress adds incremental cost only, no assumed borrow/funding; flags neither evidence nor an active pause. Realized not mark-to-market drawdown. Paired prospective validation required."}
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("--ledger",required=True);p.add_argument("--output",required=True);p.add_argument("--macro");a=p.parse_args()
 macro=json.loads(Path(a.macro).read_text()) if a.macro else None
 out=audit(json.loads(Path(a.ledger).read_text()),macro);Path(a.output).write_text(json.dumps(out,indent=2,allow_nan=False));print(json.dumps(out,indent=2))
