import math
import pandas as pd
from bot import indicators

def elliott_candidates(candles, window=3):
    # Confirm pivots only after window subsequent closed bars.
    pivots=[]
    for i in range(window,len(candles)-window):
        h=candles.high.iloc[i-window:i+window+1]
        l=candles.low.iloc[i-window:i+window+1]
        high=h.iloc[window]==h.max() and (h==h.max()).sum()==1
        low=l.iloc[window]==l.min() and (l==l.min()).sum()==1
        if high==low:
            continue
        p=(i,float(h.iloc[window] if high else l.iloc[window]),high)
        if pivots and pivots[-1][2]==high:
            if (p[1]>pivots[-1][1])==high:
                pivots[-1]=p
        else:
            pivots.append(p)
    if len(pivots)<4:
        return []
    a,b,c,d=pivots[-4:]
    direction=1 if b[1]>a[1] else -1
    x,y,z,w=[direction*p[1] for p in (a,b,c,d)]
    if not x<z<y<w:
        return []
    return [{'pattern':'possible wave 3','direction':direction,'invalidation':c[1],
             'retracement':(y-z)/(y-x),'confirmed_at':d[0]+window}]

def score(row, whale_usd=0, threshold=10000, critical_risk=False):
    if critical_risk:
        return None
    checks=[(25,whale_usd>=threshold),(20,row.get('close',math.nan)>row.get('sma200',math.nan)),
            (15,row.get('relative_volume',math.nan)>=2),
            (15,50<row.get('rsi',math.nan)<70 and row.get('macd',math.nan)>row.get('macd_signal',math.nan))]
    # Remaining 25 points reserved for unimplemented data and risk factors.
    return sum(weight for weight,passed in checks if passed)

def backtest(candles, fee=0.003, slippage=0.002, initial=10000):
    # Long-only simulated execution at next bar open, no look-ahead.
    d=indicators(candles)
    cash, units=initial,0.0
    equity=[]
    for i in range(1,len(d)):
        prev=d.iloc[i-1]
        price=float(d.open.iloc[i])
        if price<=0:
            raise ValueError('Invalid open price')
        enter=prev.close>prev.sma200 and 50<prev.rsi<70 and prev.macd>prev.macd_signal
        leave=prev.close<prev.sma200 or prev.rsi>75
        if enter and not units:
            units=cash*(1-fee)/(price*(1+slippage))
            cash=0
        elif leave and units:
            cash=units*price*(1-slippage)*(1-fee)
            units=0
        equity.append(cash+units*float(d.close.iloc[i]))
    curve=pd.Series([initial]+equity)
    return {'final_equity':float(curve.iloc[-1]),'return_pct':float((curve.iloc[-1]/initial-1)*100),
            'max_drawdown_pct':float((1-curve/curve.cummax()).max()*100),'equity':curve.tolist()}
