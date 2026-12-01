import numpy as np
import pandas as pd
from candlestick_patterns import detect,BULLISH,BEARISH

def events(candles, mode='classic', hold=10, fee=.003, slippage=.002):
    if hold<1 or not 0<=fee<1 or not 0<=slippage<1:
        raise ValueError('Invalid simulation parameters')
    signals=detect(candles,mode)
    rows=[]
    for name in sorted(BULLISH|BEARISH):
        direction=1 if name in BULLISH else -1
        for i in np.flatnonzero(signals[name].to_numpy()):
            if i+hold>=len(candles):
                continue
            entry=float(candles.open.iloc[i+1]); exit=float(candles.close.iloc[i+hold])
            gross=direction*(exit/entry-1)
            net=gross-(fee+slippage)*(1+exit/entry)
            rows.append(dict(pattern=name,mode=mode,signal=int(i),exit=int(i+hold),gross=gross,net=net))
    return pd.DataFrame(rows,columns=['pattern','mode','signal','exit','gross','net'])

def statistics(e, minimum=30):
    rows=[]
    for (mode,name),g in e.groupby(['mode','pattern']):
        n=len(g); wins=int((g.net>0).sum()); p=wins/n
        z=1.96; center=(p+z*z/(2*n))/(1+z*z/n)
        radius=z*np.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
        loss=-g.net.clip(upper=0).sum()
        rows.append(dict(mode=mode,pattern=name,n=n,directional_accuracy=float((g.gross>0).mean()),
          win_rate=p,mean_return=float(g.net.mean()),median_return=float(g.net.median()),
          profit_factor=float(g.net.clip(lower=0).sum()/loss) if loss else None,
          wilson_low=max(0,center-radius),wilson_high=min(1,center+radius),adequate_sample=n>=minimum))
    return pd.DataFrame(rows)

def walk_forward(candles, mode='classic', train=500, test=100, hold=10, minimum=30):
    if train<1 or test<1 or hold<1 or minimum<1:
        raise ValueError('Invalid window')
    e=events(candles,mode,hold)
    folds=[]
    for start in range(train,len(candles)-test+1,test):
        past=e[(e.signal>=start-train)&(e.exit<start)]
        stats=statistics(past,minimum)
        selected=[] if stats.empty else stats.loc[stats.adequate_sample & (stats.mean_return>0),'pattern'].tolist()
        future=e[(e.signal>=start)&(e.exit<start+test)&e.pattern.isin(selected)]
        folds.append({'start':start,'end':start+test,'selected':selected,'results':statistics(future,minimum).to_dict('records')})
    return folds
