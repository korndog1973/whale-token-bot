"""Frozen original BTC daily ensemble hypothesis; historical paper research only.
Fast and slow models are inspired by public descriptions, not Visser's proprietary models.
No wallet, order, signal publication, leverage, fee-free or intrabar execution.
"""
import argparse,json,math,statistics as st
from datetime import datetime,timezone,timedelta
from pathlib import Path
from urllib.request import urlopen
from urllib.parse import urlencode

DAY=86_400_000
URL="https://data-api.binance.vision/api/v3/klines"
ARMS=("cash","hold","fast","slow","both")
WINDOWS={"fast":(20,10,12,36),"slow":(60,20,20,60)}
def ms(s):return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()*1000)
def day(t):return datetime.fromtimestamp(t/1000,timezone.utc).date().isoformat()
def fetch(start="2022-09-01",end="2027-01-01"):
    a=ms(start);b=min(ms(end),int(datetime.now(timezone.utc).timestamp()*1000)//DAY*DAY)
    rows=[]
    while a<b:
        u=URL+"?"+urlencode(dict(symbol="BTCUSDT",interval="1d",startTime=a,endTime=b-1,limit=1000))
        with urlopen(u,timeout=20) as r: part=json.loads(r.read())
        if not isinstance(part,list) or not part:raise ValueError("incomplete public feed")
        rows.extend(part);new=int(part[-1][0])+DAY
        if new<=a:raise ValueError("nonadvancing data")
        a=new
    validate(rows,b);return rows
def validate(rows,end=None):
    if len(rows)<102:raise ValueError("insufficient candles")
    last=None
    for x in rows:
        t=int(x[0]);o,h,l,c,v,buy=map(float,(x[1],x[2],x[3],x[4],x[5],x[9]))
        if last is not None and t-last!=DAY:raise ValueError("candle gap or duplicate")
        if int(x[6])!=t+DAY-1 or (end is not None and t>=end):raise ValueError("unfinished candle")
        if not all(math.isfinite(a) and a>0 for a in (o,h,l,c,v)) or not 0<=buy<=v or l>min(o,c) or h<max(o,c):raise ValueError("invalid candle")
        last=t
def vote(rows,i,model):
    breakout,pressure,short,long=WINDOWS[model]
    if i<max(breakout,pressure,long):return False
    prior=rows[i-breakout:i]; closes=[float(x[4]) for x in rows[i-long+1:i+1]]
    momentum=float(rows[i][4])>max(float(x[2]) for x in prior)
    recent=rows[i-pressure+1:i+1]; demand=sum(float(x[9]) for x in recent)>0.5*sum(float(x[5]) for x in recent)
    trend=st.mean(closes[-short:])>st.mean(closes)
    return sum((momentum,demand,trend))>=2
def evaluate(rows,start,end,fee):
    validate(rows)
    ids=[i for i,r in enumerate(rows) if start<=day(int(r[0]))<end]
    if not ids or ids[0]<61 or fee<0 or fee>=1:raise ValueError("invalid window or fee")
    results={}
    for arm in ARMS:
        equity=1.;peak=1.;dd=0.;position=0;trades=0;days=0
        previous=ids[0]
        for i in ids:
            if i!=previous and i!=previous+1:raise ValueError("non-contiguous window")
            if arm=="cash":wanted=0
            elif arm=="hold":wanted=1
            else:
                fast=vote(rows,i-1,"fast");slow=vote(rows,i-1,"slow")
                wanted=int(fast if arm=="fast" else slow if arm=="slow" else fast and slow)
            if wanted!=position:
                equity*=1-fee;trades+=1
            position=wanted;days+=position
            # Next open marks the prior position; last day uses its close
            start_px=float(rows[i][1])
            end_px=float(rows[i+1][1]) if i<ids[-1] else float(rows[i][4])
            if position:equity*=end_px/start_px
            if i==ids[-1] and position:equity*=1-fee;trades+=1;position=0
            peak=max(peak,equity);dd=max(dd,1-equity/peak);previous=i
        results[arm]={"return_pct":round((equity-1)*100,3),"daily_mark_drawdown_pct":round(dd*100,3),"one_way_fills":trades,"in_market_days":days}
    return results
def main():
    p=argparse.ArgumentParser();p.add_argument("--input");p.add_argument("--out",default="ensemble-result.json");p.add_argument("--forward",action="store_true")
    a=p.parse_args();rows=json.loads(Path(a.input).read_text()) if a.input else fetch(end=datetime.now(timezone.utc).date().isoformat() if a.forward else "2027-01-01")
    validate(rows);result={"mode":"paper_research_only","order_execution":False,"source":"Binance Spot BTCUSDT completed daily candles; no live signals","history":len(rows),
      "rules":WINDOWS,"assumptions":"Long/cash, votes >=2/3, prior-day close determines next-open position, no leverage, fees each change and final settlement, no tax/spread/market-impact model beyond cost stress. Daily marks understate intraday drawdown. Not independent holdout; no retuning from results. CARM and Tide tested separately prospectively.",
      "windows":{}}
    for start,end in (("2023-01-01","2025-01-01"),("2025-01-01","2026-12-31")):
        result["windows"][start+" to "+end]={str(bps):evaluate(rows,start,end,bps/10000) for bps in (20,40,487)}
    if a.forward:
        # Frozen before Jan 1. Evaluate completed days only, using modeled next-open fills rather than real orders.
        start="2027-01-01";end=datetime.now(timezone.utc).date().isoformat()
        result["forward_research"]={"start":start,"end_exclusive":end,"note":"Frozen-rule forward simulation, not executable fills or live trades.","results":{str(bps):evaluate(rows,start,end,bps/10000) for bps in (20,40,487)} if end>start else {}}
    Path(a.out).write_text(json.dumps(result,indent=2,allow_nan=False));print(json.dumps(result,indent=2))
if __name__=="__main__":main()
