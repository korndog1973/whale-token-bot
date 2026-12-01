import numpy as np
import pandas as pd
from phase4 import signals, assess_direction

def bars():
    c=np.linspace(100,200,400)+np.sin(np.arange(400))*2
    return pd.DataFrame(dict(timestamp=1704067200+np.arange(400)*86400,open=c-.2,high=c+1,low=c-1,close=c,volume=100))

def test_scores_and_causality():
    d=bars()
    s=signals(d)
    assert s.long.between(0,100).all()
    assert s.short.between(0,100).all()
    pd.testing.assert_frame_equal(s.iloc[:300],signals(d.iloc[:300]))

def test_nontradable_and_research_only():
    q=assess_direction(bars(),'index')
    assert q['direction']=='NO TRADE'
    assert q['plan'] is None
    assert q['qualified'] is False
    assert q['short_access_verified'] is False
    assert q['historical_long']['trades']>=0
