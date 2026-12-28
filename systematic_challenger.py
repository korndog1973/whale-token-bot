"""Research-only fixed multi-horizon long/cash challenger.
No broker calls or live trading. Completed previous-day OHLC only; next-open fills.
"""
import argparse,json,math,statistics as st
from datetime import date
from pathlib import Path
ARMS=("capped_hold","trend60","ensemble")
HORIZONS=(20,60,120)
START=10000.
CAP=.20
RISK=.08  # annualized individual risk budget, not a guaranteed portfolio volatility
def validate(raw,calendar="crypto"):
    keys=sorted(raw)
    if len(keys)!=3:raise ValueError("exactly three assets required")
    ds=None; out={}
    for k in keys:
        rows=raw[k]; dates=[date.fromisoformat(r[0]) for r in rows]
        if dates!=sorted(set(dates)):raise ValueError("duplicate/out-of-order")
        if calendar=="crypto" and any((b-a).days!=1 for a,b in zip(dates,dates[1:])):raise ValueError("gap")
        if calendar=="equity" and (any(d.weekday()>4 for d in dates) or any((b-a).days>4 for a,b in zip(dates,dates[1:]))):raise ValueError("invalid equity calendar")
        if ds is not None and ds!=dates:raise ValueError("unaligned sessions")
        ds=dates
        for _,o,h,l,c in rows:
            if not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:raise ValueError("invalid bar")
        out[k]=rows
    return ds,out
def weights(data,i,arm,calendar="crypto"):
    # i is execution open; all signal inputs end at i-1 close.
    if i<121:raise ValueError("warmup")
    result={}
    for symbol,r in data.items():
        c=[v[4] for v in r[i-121:i]]
        daily=[c[j]/c[j-1]-1 for j in range(len(c)-20,len(c))]
        vol=st.pstdev(daily)*math.sqrt(365 if calendar=="crypto" else 252)
        cap=min(CAP,RISK/vol) if vol>0 else CAP
        if arm=="capped_hold":score=1.
        elif arm=="trend60":score=float(c[-1]>c[-61])
        elif arm=="ensemble":score=sum(c[-1]>c[-h-1] for h in HORIZONS)/3.
        else:raise ValueError("unknown arm")
        result[symbol]=cap*score
    return result
def run(raw,start,end,arm,fee,calendar="crypto"):
    dates,data=validate(raw,calendar); idx=[i for i,d in enumerate(dates) if date.fromisoformat(start)<=d<=date.fromisoformat(end)]
    if not idx or idx[0]<121:raise ValueError("warmup or empty window")
    cash=START; q={k:0. for k in data}; curve=[]; turn=cost=0.; count=0; exposure=[]
    for i in idx:
        prices={k:r[i][1] for k,r in data.items()}
        value=cash+sum(q[k]*prices[k] for k in q)
        # Initial rebalance and every Monday, before seeing current daily close.
        if i==idx[0] or dates[i].isocalendar()[:2]!=dates[i-1].isocalendar()[:2]:
            w=weights(data,i,arm,calendar); target={k:w[k]*value/prices[k] for k in q}
            trades={k:(target[k]-q[k])*prices[k] for k in q}
            fee_paid=sum(abs(v) for v in trades.values())*fee
            trade_notional=sum(abs(v) for v in trades.values())
            cash-=sum(trades.values())+fee_paid;q=target
            if cash<0:raise RuntimeError("unfunded trade")
            turn+=trade_notional;cost+=fee_paid;count+=sum(abs(v)>1e-7 for v in trades.values())
        value=cash+sum(q[k]*prices[k] for k in q)
        if i==idx[-1]:
            residual=sum(q[k]*prices[k] for k in q)
            exit_cost=residual*fee
            turn+=residual;cost+=exit_cost;count+=sum(q[k]>0 for k in q)
            value-=exit_cost
        curve.append(value)
        exposure.append(sum(q[k]*prices[k] for k in q)/value)
    returns=[b/a-1 for a,b in zip([START]+curve[:-1],curve)]
    peak=START;dd=0.
    for v in curve: peak=max(v,peak);dd=max(dd,1-v/peak)
    n=len(curve); sigma=st.pstdev(returns); sharpe=st.mean(returns)/sigma*math.sqrt(365 if calendar=="crypto" else 252) if sigma else 0.
    return {"arm":arm,"period":[start,end],"fee_bps_per_side":fee*1e4,"days":n,"end_equity":round(curve[-1],2),
            "net_return_pct":round(100*(curve[-1]/START-1),2),"max_daily_open_drawdown_pct":round(dd*100,2),
            "annualized_sharpe_zero_cash_yield":round(sharpe,3),"annualized_cagr_pct":round(100*((curve[-1]/START)**((365 if calendar=="crypto" else 252)/n)-1),2),
            "cost":round(cost,2),"turnover_dollars":round(turn,2),"fills":count,"avg_gross_pct":round(st.mean(exposure)*100,2)}
def main():
    p=argparse.ArgumentParser();p.add_argument("--input",required=True);p.add_argument("--output",required=True);a=p.parse_args()
    data=json.loads(Path(a.input).read_text())
    windows=[("2022-01-01","2024-12-31"),("2025-01-01","2025-12-31"),("2026-01-01","2026-12-27"),("2025-01-01","2026-12-27")]
    results=[run(data["bars"],s,e,arm,fee,data.get("calendar","crypto")) for s,e in windows for arm in ARMS for fee in (.002,.004)]
    out={"mode":"paper_research_only","order_execution":False,"source":data["source"],"calendar":data.get("calendar","crypto"),"fee_note":"hypothetical 20/40 bps total cost each side; zero cash yield; no leverage/shorting","arms":list(ARMS),"results":results}
    Path(a.output).write_text(json.dumps(out,indent=2,allow_nan=False))
    for r in results:print(r)
if __name__=="__main__":main()
