import pandas as pd
from historical_data import Cache,normalize
from historical_features import resample,historical_context,wave_features
from portfolio import metrics,simulate

def sample():
    return normalize([[i*60,100,102,99,101,10] for i in range(12)],60,now=10000)
def test_cache(tmp_path):
    d=sample(); cache=Cache(str(tmp_path/'test.db'))
    cache.save('demo','BTC',60,d); cache.save('demo','BTC',60,d)
    assert len(cache.load('demo','BTC',60))==12
def test_resample():
    d=resample(sample(),60,240)
    assert len(d)==3 and d.volume.iloc[0]==40
def test_context():
    d=historical_context(sample(),pd.DataFrame(),60)
    assert d.security.isna().all()
def test_wave_causal():
    d=sample()
    pd.testing.assert_frame_equal(wave_features(d).iloc[:8],wave_features(d.iloc[:8]))
def test_metrics():
    assert abs(metrics([100,120,90])['drawdown']-.25)<1e-9
def test_gate():
    d=sample(); d['atr']=1.; d['resistance']=120.
    sig=pd.Series(True,index=d.index); no=~sig
    assert simulate(d,sig,no)['return']==0
    assert simulate(d,sig,no,require_gates=False)['open_units']>0
