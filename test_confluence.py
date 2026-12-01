import numpy as np
import pandas as pd
from strategy_library import features,strategies
from risk_manager import position_plan,trailing_stop
from confluence_engine import qualify
from confluence_backtester import compare

def sample():
    c=100+np.arange(260)*.1+np.sin(np.arange(260))
    return pd.DataFrame({'open':c-.1,'close':c,'high':c+1,'low':c-1,'volume':100.})
def test_features_causal():
    d=sample(); a=features(d)
    pd.testing.assert_frame_equal(a.iloc[:220],features(d.iloc[:220]))
    assert len(strategies(a).columns)==5
    assert a.stoch_k.dropna().between(0,100).all()
def test_risk():
    p=position_plan(10000,100,98,2,120)
    assert p and p['rr']>=2 and p['units']*100<=10000
    assert position_plan(10000,100,98,2,101) is None
    assert trailing_stop(95,100,2)==96
def test_categories():
    args=dict(security=True,liquidity=True,capital=10000,entry=100,wick=98,atr=2,target=120)
    c=dict(sma=True,rsi=True,macd=True,volume=True,support=True,candle=True)
    a=qualify(c,**args)
    assert a['qualified'] and len(a['categories'])==5
    args['security']=None
    assert not qualify(c,**args)['qualified']
def test_folds():
    f=compare(sample(),train=200,test=30)
    assert len(f)==2 and f[0]['end']==f[1]['start']
