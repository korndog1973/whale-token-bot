import time
import pandas as pd
import requests
import historical_data as h
import market_feeds as m
from global_market import Asset
def test_kraken_pair(monkeypatch):
    seen={}
    def get(url,params):
        seen.update(params)
        return {'error':[],'result':{'pair':[[1,2,3,1,2,2,4,1],[2,2,3,1,2,2,4,1]],'last':2}}
    monkeypatch.setattr(h,'get',get)
    assert len(h.kraken('XBTUSD'))==1
    assert seen['pair']=='XBTUSD'
def test_fallback(monkeypatch):
    a=Asset('BTC','Kraken','crypto','USD','XBTUSD')
    now=int(time.time())
    d=pd.DataFrame({'timestamp':[now-i*86400 for i in range(202,0,-1)],'volume':[1]*202})
    def fail(*args): raise requests.HTTPError('blocked')
    monkeypatch.setattr(m,'fetch_asset',fail)
    monkeypatch.setattr(m,'coinbase',lambda a:d)
    out=m.fetch_with_fallback(a,'kraken')
    assert out.attrs['provider']=='coinbase'
    assert out.attrs['attempts'][0]['error']=='HTTPError'
