import numpy as np
import pandas as pd
from global_market import Asset,scan
from community_scan import UNIVERSE,snapshot
def test_price_only():
    c=np.linspace(100,150,250)
    d=pd.DataFrame({'timestamp':np.arange(250)*86400,'open':c,'high':c+1,'low':c-1,'close':c,'volume':0})
    r=scan(Asset('XAUUSD','spot','commodity_spot','USD','xauusd'),d)
    assert r['technical']['close']==150
    assert r['technical']['obv'] is None
    assert r['technical']['support']==min(d.low.iloc[-21:-1])
    assert r['technical']['resistance']==max(d.high.iloc[-21:-1])
    assert r['qualified'] is False and not r['candidates']
def test_expanded_universe():
    assets = [a for a, _ in UNIVERSE]
    assert len({a.key for a in assets}) == len(assets)
    assert {'QQQ', 'SPY', '^GSPC', '^KS11', '^HSI', '^N225', '^FTSE'} <= {a.symbol for a in assets}
    crypto = {a.symbol for a in assets if a.kind == 'crypto'}
    assert {'BTC', 'ETH', 'SOL', 'HYPE', 'DRV', 'GRVT', 'BP', 'ZEC',
            'AVAX', 'LINK', 'XRP', 'LTC', 'ATOM', 'UNI'} <= crypto
    assert not crypto.intersection({'ADA', 'DOT', 'DOGE', 'BCH', 'ALGO'})
