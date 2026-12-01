import pandas as pd
from bot import indicators, whale_alert

def test_history():
    c = pd.Series(range(1,201),dtype=float)
    d = indicators(pd.DataFrame({'close':c,'high':c+1,'low':c-1,'volume':100}))
    assert pd.isna(d.sma200.iloc[198])
    assert d.sma200.iloc[-1] == 100.5
    assert d.rsi.iloc[-1] == 100

def test_whale():
    assert whale_alert({'side':'buy','usd':10000},10000)
    assert not whale_alert({'side':'buy','usd':9999},10000)
    assert not whale_alert({'side':'transfer','usd':20000},10000)
