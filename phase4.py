"""Directional research, not executable orders or calibrated probabilities."""
import pandas as pd

def signals(d):
    c=d.close
    fast=c.ewm(span=21,adjust=False).mean()
    slow=c.ewm(span=55,adjust=False).mean()
    trend=c.rolling(200).mean()
    delta=c.diff()
    up=delta.clip(lower=0).ewm(alpha=1/14,adjust=False).mean()
    down=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False).mean()
    rsi=100*up/(up+down)
    macd=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    hist=macd-macd.ewm(span=9,adjust=False).mean()
    support=d.low.shift().rolling(20).min()
    resistance=d.high.shift().rolling(20).max()
    bull=(c>d.open)&(d.close.shift()<d.open.shift())&(c>=d.open.shift())&(d.open<=c.shift())
    bear=(c<d.open)&(c.shift()>d.open.shift())&(c<=d.open.shift())&(d.open>=c.shift())
    # Previous completed calendar week only; no partial-week lookahead.
    dates=pd.to_datetime(d.timestamp,unit='s',utc=True)
    weeks=dates.dt.tz_localize(None).dt.to_period('W-SUN')
    weekly=c.groupby(weeks).last()
    wfast=weekly.rolling(10).mean().shift()
    wslow=weekly.rolling(20).mean().shift()
    wb=weeks.map(wfast>wslow)
    ws=weeks.map(wfast<wslow)
    def score(parts):
        return sum(flag.fillna(False).astype(int)*weight for flag,weight in parts)
    long=score([(c>trend,20),(fast>slow,20),(rsi.between(50,70),15),(hist>0,15),(bull|(c>resistance),15),(wb,15)])
    short=score([(c<trend,20),(fast<slow,20),(rsi.between(30,50),15),(hist<0,15),(bear|(c<support),15),(ws,15)])
    atr=pd.concat([d.high-d.low,(d.high-c.shift()).abs(),(d.low-c.shift()).abs()],axis=1).max(axis=1).rolling(14).mean()
    ready=trend.notna()&weeks.map(wslow.notna()).fillna(False)&atr.gt(0)&c.gt(0)&(atr/c<0.10)
    direction=pd.Series(0,index=d.index)
    direction.loc[ready&(long>=75)&(long-short>=20)&wb]=1
    direction.loc[ready&(short>=75)&(short-long>=20)&ws]=-1
    return pd.DataFrame(dict(long=long,short=short,direction=direction,atr=atr,bull=bull,bear=bear,weekly_bull=wb,weekly_bear=ws))

def simulate(d,s,side,cost=0.003):
    # Next open entry, one position at a time, 10-bar maximum hold.
    # Stop first if both touched; adverse opening gaps respected.
    returns=[]
    i=200
    while i<len(d)-11:
        if s.direction.iloc[i]!=side:
            i+=1
            continue
        entry=float(d.open.iloc[i+1]); risk=2*float(s.atr.iloc[i])
        if entry<=0 or risk<=0 or risk>=entry/3:
            i+=1
            continue
        stop=entry-side*risk; target=entry+side*2*risk
        for j in range(i+1,i+11):
            b=d.iloc[j]
            if (side==1 and b.low<=stop) or (side==-1 and b.high>=stop):
                exit_price=min(stop,b.open) if side==1 else max(stop,b.open)
                break
            if (side==1 and b.high>=target) or (side==-1 and b.low<=target):
                exit_price=target
                break
            exit_price=b.close
        returns.append(float(side*(exit_price-entry)/entry-cost))
        i=j+1
    return dict(trades=len(returns),mean_net_return=sum(returns)/len(returns) if returns else None,win_rate=sum(x>0 for x in returns)/len(returns) if returns else None,round_trip_cost=cost,method='historical fixed rules; not out-of-sample; borrow/funding excluded')

def assess_direction(d,kind):
    d=d.reset_index(drop=True)
    s=signals(d); row=s.iloc[-1]
    side=int(row.direction) if kind in ('crypto','equity','etf') else 0
    price=float(d.close.iloc[-1]); risk=2*float(row.atr)
    plan=None
    if side and 0<risk<price/3:
        plan=dict(reference=price,entry_zone=[price-risk/8,price+risk/8],stop=price-side*risk,targets=[price+side*risk*n for n in (1,2,3)],reference_reward_risk=[1,2,3],currency_note='native quote currency; hypothetical')
    else:
        side=0
    return dict(long_score=int(row.long),short_score=int(row.short),direction={1:'LONG',-1:'SHORT',0:'NO TRADE'}[side],plan=plan,bullish_reversal=bool(row.bull),bearish_reversal=bool(row.bear),weekly_bull=bool(row.weekly_bull),weekly_bear=bool(row.weekly_bear),historical_long=simulate(d,s,1),historical_short=simulate(d,s,-1),short_access_verified=False,qualified=False)
