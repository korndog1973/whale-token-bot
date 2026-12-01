import math
import numpy as np
import pandas as pd
from strategy_library import features,strategies
from historical_features import wave_features
from risk_manager import position_plan,trailing_stop

def metrics(curve,periods=365):
    a=np.asarray(curve,dtype=float)
    returns=a[1:]/a[:-1]-1
    sd=returns.std() if len(returns) else 0
    downside=np.sqrt(np.mean(np.minimum(returns,0)**2)) if len(returns) else 0
    mean=returns.mean() if len(returns) else 0
    return {'return':float(a[-1]/a[0]-1),'drawdown':float(max(1-a/np.maximum.accumulate(a))),
            'sharpe':float(mean/sd*math.sqrt(periods)) if sd else None,
            'sortino':float(mean/downside*math.sqrt(periods)) if downside else None}

def simulate(d,entry_signal,exit_signal,start=0,end=None,capital=10000,periods=365,require_gates=True):
    end=len(d) if end is None else end
    cash=capital; units=0.; stop=target=0.; curve=[capital]; trades=0
    for i in range(start,end):
        bar=d.iloc[i]; op=float(bar.open); close=float(bar.close)
        if i>start:
            prev=d.iloc[i-1]
            safe=prev.get('security') in (True,) and prev.get('liquidity') in (True,)
            if units and (bool(exit_signal.iloc[i-1]) or (require_gates and not safe)):
                cash+=units*op*.998*.997; units=0.; trades+=1
            elif not units and bool(entry_signal.iloc[i-1]) and (safe or not require_gates):
                plan=position_plan(cash,op,float(prev.low),float(prev.atr),float(prev.resistance))
                if plan:
                    units=plan['units']; cash-=units*op*1.002*1.003; stop=plan['stop']; target=plan['target']
        if units:
            fill=None
            if bar.low<=stop: fill=min(op,stop)
            elif bar.high>=target: fill=target
            if fill is not None:
                cash+=units*fill*.998*.997; units=0.; trades+=1
            else:
                stop=trailing_stop(stop,close,float(bar.atr))
        curve.append(cash+units*close*.998*.997)
    return dict(metrics(curve,periods),trades=trades,equity=curve,open_units=units)

def ranked_walk_forward(candles,train=500,test=100,minimum=5,periods=365,require_gates=True):
    if min(train,test,minimum,periods)<1: raise ValueError('Positive settings required')
    d=features(candles); w=wave_features(d)
    # Existing wave3 candidate is confirmed after a breakout, not a wave2 entry.
    d['wave2_candidate']=False
    d['fib_support']=w.fib_support
    s=strategies(d); s['wave3_confirmed']=w.wave3_candidate&w.fib_support&d.hammer&d.get('whale_buy',pd.Series(False,index=d.index)).eq(True)
    names=[k for k in s if k!='bearish_exit']
    folds=[]
    for start in range(train,len(d)-test+1,test):
        results={k:simulate(d,s[k],s.bearish_exit,start-train,start,periods=periods,require_gates=require_gates) for k in names}
        ranking=sorted([k for k in names if results[k]['trades']>=minimum and results[k]['return']>0],key=lambda k:results[k]['return'],reverse=True)
        selected=ranking[0] if ranking else None
        folds.append({'start':start,'end':start+test,'ranking':ranking,'training':results,'selected':selected,'held_out':simulate(d,s[selected],s.bearish_exit,start,start+test,periods=periods,require_gates=require_gates) if selected else None})
    return folds
