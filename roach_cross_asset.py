"""Original, transparent Roach cross-asset research proxy (not Visser's proprietary CARM).
Read-only daily prices; no order execution, no existing bot state mutations.
"""
from __future__ import annotations
import argparse,json,math,statistics as st
from datetime import datetime, timezone, timedelta
from pathlib import Path

SYMBOLS=("SPY","HYG","LQD","IEF","SHY","RSP","SPHB","SPHQ","UUP","CPER","GLD","QQQ","IWM")
VERSION="roach-cross-asset-proxy-v1"
def stamp(s):
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    if t.tzinfo is None: raise ValueError("timestamp must be timezone aware")
    return t.astimezone(timezone.utc)

def series(rows, asof):
    out={}
    for timestamp, close in rows:
        t=stamp(timestamp)
        day=t.date()
        # Equity daily stamps are start of their NY session date; wait until the
        # following UTC midnight, conservatively, for BOTH markets.
        if datetime.combine(day+timedelta(days=1),datetime.min.time(),timezone.utc)>asof: continue
        if day in out or not math.isfinite(close) or close<=0: raise ValueError("duplicate/invalid close")
        out[day]=float(close)
    return out
def sign(v, ref): return int(v>ref)-int(v<ref)
def ret(values, i, n): return values[i]/values[i-n]-1
def trend(values,i): return sign(values[i],st.mean(values[i-49:i+1]))
def rolling_returns(v,i,n=20): return [ret(v,j,1) for j in range(i-n+1,i+1)]
def avg_corr(rows):
    pairs=[st.correlation(a,b) if st.pstdev(a)>0 and st.pstdev(b)>0 else 0.0
           for j,a in enumerate(rows) for b in rows[j+1:]]
    return st.mean(pairs)
def rsi(v,i,n=14):
    delta=[v[j]-v[j-1] for j in range(i-n+1,i+1)]
    up=sum(max(d,0) for d in delta); down=sum(max(-d,0) for d in delta)
    return 50 if up==down==0 else 100 if down==0 else 100-100/(1+up/down)

def evaluate(data,as_of):
    t=stamp(as_of); stock={s:series(data["stock"][s],t) for s in SYMBOLS}
    btc=series(data["btc"],t)
    days=sorted(stock["SPY"])
    missing={"version":VERSION,"mode":"paper_research_only","order_execution":False,
             "as_of":t.isoformat(),"status":"unavailable","btc_gate":"stay_out"}
    if len(days)<100 or not btc: return dict(missing,reason="insufficient history")
    if any(set(stock[s])!=set(days) for s in SYMBOLS): return dict(missing,reason="unaligned equity sessions")
    if (t.date()-days[-1]).days>4 or max(btc)!=t.date()-timedelta(days=1):
        return dict(missing,reason="stale equity/BTC data")
    p={s:[stock[s][d] for d in days] for s in SYMBOLS}
    def ratio(a,b): return [x/y for x,y in zip(p[a],p[b])]
    credit=[ratio("HYG","LQD"),ratio("HYG","IEF")]
    factor=[ratio("RSP","SPY"),ratio("SPHB","SPHQ"),ratio("IWM","SPY")]
    cross=ratio("CPER","GLD")
    risk=[]; history=[]; score_history=[]
    # 20-day realized vol, dispersion, and correlation compared with their
    # trailing 50-session medians. These are original proxies, not exact CARM.
    vol={i:st.pstdev(rolling_returns(p["SPY"],i)) for i in range(20,len(days))}
    disp={i:st.pstdev([ret(p[s],i,20) for s in ("QQQ","IWM","RSP")]) for i in range(20,len(days))}
    corr={i:avg_corr([rolling_returns(p[s],i) for s in ("SPY","QQQ","IWM")]) for i in range(20,len(days))}
    for i in range(69,len(days)):
        def calm(d): return -sign(d[i],st.median(d[j] for j in range(i-49,i+1)))
        pillars={
          "credit":st.mean(trend(v,i) for v in credit),
          "equity_volatility":st.mean((trend(p["SPY"],i),calm(vol))),
          "dispersion":calm(disp),"correlation":calm(corr),
          "rates_macro":st.mean((-trend(p["UUP"],i),-trend(ratio("IEF","SHY"),i))),
          "factor_breadth":st.mean(trend(v,i) for v in factor),
          "cross_asset":trend(cross,i)}
        score=(1+st.mean(pillars.values()))/2
        score_history.append(score)
        if len(score_history)<50: continue
        ma=st.mean(score_history[-50:])
        regime="risk_on" if score>=.55 and score>ma else "risk_off" if score<=.45 and score<ma else "mixed"
        risk.append(regime)
        history.append({"date":days[i].isoformat(),"regime":regime,"risk_appetite":round(score,5),
                        "score_ma50":round(ma,5),"pillars":pillars,"spy_rsi14":round(rsi(p["SPY"],i),3),
                        "spy_3day_return":round(ret(p["SPY"],i,3),6)})
    if len(risk)<40: return dict(missing,reason="need 40 valid regime sessions after warmup",available_regime_sessions=len(risk))
    bdays=sorted(btc)
    if len(bdays)<20 or any((b-a).days!=1 for a,b in zip(bdays,bdays[1:])): return dict(missing,reason="incomplete BTC daily history")
    bp=[btc[d] for d in bdays]
    weak=bp[-1]<st.mean(bp[-20:])
    off20=risk[-20:].count("risk_off");off40=risk[-40:].count("risk_off");on40=risk[-40:].count("risk_on")
    # Research only. Strong BTC trend is NOT an independent long entry.
    gate="stay_out" if off20>=12 and weak else "no_macro_veto"
    window=history[-40:]
    oversold=any(x["spy_rsi14"]<30 for x in window)
    # Require a drop before a later rebound, no lookahead. Panic remains a watch,
    # not a bottom prediction. Credit/cross-asset improving is separate context.
    falls=[i for i,x in enumerate(window) if x["spy_3day_return"]<=-.02]
    thrust=bool(falls and window[-1]["spy_3day_return"]>=.02 and falls[0]<len(window)-1)
    prior=history[-2]["pillars"];latest=history[-1]
    confirmed=latest["pillars"]["credit"]>prior["credit"] and latest["pillars"]["cross_asset"]>prior["cross_asset"]
    return dict(missing,status="fresh",reason="validated daily data",source=data.get("source","unspecified"),
        last_equity_session=days[-1].isoformat(),last_btc_session=bdays[-1].isoformat(),
        latest=latest,regime_sessions=len(risk),risk_off_20=off20,risk_off_40=off40,risk_on_40=on40,
        btc_weak_20dma=weak,btc_gate=gate,panic_watch=off40>=32,
        washout_rebound_watch=off40>=32 and oversold and thrust,lagging_confirmation=confirmed,
        overheated_watch=on40>=32 and latest["spy_rsi14"]>70,
        daily_history=history)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--input",required=True);parser.add_argument("--as-of",required=True);parser.add_argument("--output",required=True)
    args=parser.parse_args()
    try: report=evaluate(json.loads(Path(args.input).read_text()),args.as_of)
    except (ValueError,KeyError,TypeError,ZeroDivisionError) as e:
        report={"version":VERSION,"mode":"paper_research_only","order_execution":False,"status":"unavailable","btc_gate":"stay_out","reason":str(e)}
    dst=Path(args.output); tmp=dst.with_suffix(".tmp");tmp.write_text(json.dumps(report,indent=2,allow_nan=False));tmp.replace(dst)
    print(json.dumps({k:v for k,v in report.items() if k!="daily_history"},indent=2,allow_nan=False))
if __name__=="__main__": main()
