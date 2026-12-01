import pandas as pd
from global_market import Asset,ingest,scan
from historical_data import Cache

def test_csv(tmp_path):
    a=Asset('AAPL','NASDAQ','equity','USD','AAPL')
    p=tmp_path/'bars.csv'
    pd.DataFrame({'timestamp':[86400,172800],'open':[10,11],'high':[12,13],'low':[9,10],'close':[11,12],'volume':[100,120]}).to_csv(p,index=False)
    c=Cache(str(tmp_path/'cache.db'))
    d=ingest(a,'csv',path=p,cache=c)
    assert len(c.load('csv',a.key,86400))==2
    assert scan(a,d)['qualified'] is False
