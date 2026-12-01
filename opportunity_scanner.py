"""Research ranking only; never authorizes orders."""
import pandas as pd
from global_market import scan
from phase3 import assess
from market_feeds import fetch_asset,fetch_with_fallback,FeedUnavailable

def scan_universe(universe,cache=None,now=None):
    now=pd.Timestamp.now(tz='UTC') if now is None else pd.Timestamp(now)
    results=[]
    for asset,source in universe:
        try:
            d=fetch_with_fallback(asset,source,cache,now)
            if len(d)<201: raise ValueError('Insufficient daily history')
            age=(now-pd.to_datetime(d.timestamp.iloc[-1],unit='s',utc=True)).total_seconds()
            if not 0<=age<=7*86400: raise ValueError('Stale bars')
            result=scan(asset,d)
            result.update(assess(d, continuous=asset.kind=='crypto',
                                 executable_proxy=asset.kind in ('crypto','equity','etf')))
            result['provider']=d.attrs.get('provider',source)
            result['attempts']=d.attrs.get('attempts',[])
            result['qualified']=False
            results.append(result)
        except Exception as exc:
            results.append({'asset':asset.key,'qualified':False,'ranking_score':None,'error':type(exc).__name__,'attempts':getattr(exc,'attempts',[])})
    return sorted(results,key=lambda x:-1 if x['ranking_score'] is None else x['ranking_score'],reverse=True)
