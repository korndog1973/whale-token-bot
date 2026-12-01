import numpy as np
import pandas as pd
from strategy_library import features,strategies
from risk_manager import position_plan

def compare(candles,train=500,test=100,hold=10,mode='crypto',minimum=10):
    if min(train,test,hold,minimum)<1:
        raise ValueError('Positive windows required')
    d=features(candles,mode)
    timing=d.hammer|d.bullish_engulfing|d.morning_star
    trend=d.regime.eq('uptrend')
    mom=d.rsi>d.rsi.shift()
    vol=d.relative_volume>=1.5
    whale=d.get('whale_buy',pd.Series(False,index=d.index)).eq(True)
    masks={'A':timing,'B':timing&trend,'C':timing&trend&mom,'D':timing&trend&mom&vol,'E':timing&trend&mom&vol&whale}
    masks.update({k:v for k,v in strategies(d).items() if k!='bearish_exit'})
    def run(mask,start,end):
        equity=10000.; curve=[equity]; returns=[]; i=start
        while i<end-hold:
            if not bool(mask.iloc[i]):
                i+=1; continue
            row=d.iloc[i]; entry=float(d.open.iloc[i+1])
            plan=position_plan(equity,entry,float(row.low),float(row.atr),float(row.resistance))
            if plan is None:
                i+=1; continue
            exit_price=float(d.close.iloc[i+hold]); j=i+hold
            for k in range(i+1,i+hold+1):
                bar=d.iloc[k]
                if bar.open<=plan['stop'] or bar.low<=plan['stop']:
                    exit_price=min(float(bar.open),plan['stop']); j=k; break
                if bar.high>=plan['target']:
                    exit_price=plan['target']; j=k; break
            pnl=plan['units']*(exit_price*.998*.997-entry*1.002*1.003)
            returns.append(pnl); equity+=pnl; curve.append(equity); i=j+1
        a=np.array(curve); losses=-sum(min(x,0) for x in returns)
        return {'trades':len(returns),'return':equity/10000-1,'closed_trade_drawdown':float(max(1-a/np.maximum.accumulate(a))),
          'profit_factor':sum(max(x,0) for x in returns)/losses if losses else None}
    folds=[]
    for start in range(train,len(d)-test+1,test):
        training={k:run(v,start-train,start) for k,v in masks.items()}
        eligible=[k for k,v in training.items() if v['trades']>=minimum and v['return']>0]
        selected=max(eligible,key=lambda k:training[k]['return']) if eligible else None
        folds.append({'start':start,'end':start+test,'selected':selected,'training':training,'test':{k:run(v,start,start+test) for k,v in masks.items()}})
    return folds
