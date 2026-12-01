import pandas as pd
from strategy_library import features
from research import elliott_candidates

def resample(d,base_seconds,target_seconds):
    if target_seconds<base_seconds or target_seconds%base_seconds: raise ValueError('Incompatible interval')
    x=d.copy(); x.index=pd.to_datetime(x.timestamp,unit='s',utc=True)
    r=x.resample(pd.Timedelta(seconds=target_seconds),origin='epoch')
    out=r.agg({'open':'first','high':'max','low':'min','close':'last','volume':'sum'})
    out=out[r.close.count()==target_seconds//base_seconds].dropna()
    out['timestamp']=out.index.astype('int64')//10**9
    return out.reset_index(drop=True)
def multi_timeframe(d,seconds,frames=(3600,14400,86400)):
    result={}
    for frame in frames:
        if frame>=seconds and frame%seconds==0:
            x=resample(d,seconds,frame)
            if len(x): result[frame]=features(x)
    return result
def wave_features(d):
    # Confirm only with data available at each close.
    rows=[]
    for i in range(len(d)):
        x=d.iloc[max(0,i-200):i+1]
        candidates=elliott_candidates(x)
        w=candidates[0] if candidates else {}
        # Prior completed swing range, not a certified wave count.
        prior=x.iloc[:-1].tail(50)
        lo=prior.low.min(); hi=prior.high.max()
        levels=[hi-(hi-lo)*f for f in (.382,.5,.618,.786)]
        near=any(abs(x.close.iloc[-1]-v)<=x.close.iloc[-1]*.01 for v in levels)
        rows.append({'wave3_candidate':w.get('direction')==1,'fib_support':near,'wave_invalidation':w.get('invalidation')})
    return pd.DataFrame(rows,index=d.index)
def historical_context(d,records,seconds):
    # Records are timestamped by availability, not by later discovery.
    x=d.copy(); x['available_at']=x.timestamp+seconds
    needed=['available_at','whale_buy','whale_sell','security','liquidity']
    if records.empty:
        for name in needed[1:]: x[name]=None
        return x
    return pd.merge_asof(x.sort_values('available_at'),records[needed].sort_values('available_at'),on='available_at',direction='backward',tolerance=seconds)
