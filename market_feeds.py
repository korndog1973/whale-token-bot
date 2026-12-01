"""Explicit-symbol public daily data adapters; provider terms apply."""
import io,re,time,os
import pandas as pd
import requests
from historical_data import normalize
from global_market import ingest

def stooq(asset,cache=None):
    symbol=asset.provider_symbol.lower()
    if not re.fullmatch(r'[a-z0-9.^_=-]+',symbol): raise ValueError('Invalid provider symbol')
    response=requests.get('https://stooq.com/q/d/l/',params={'s':symbol,'i':'d'},timeout=25)
    response.raise_for_status()
    d=pd.read_csv(io.StringIO(response.text))
    d.columns=d.columns.str.lower()
    d['timestamp']=pd.to_datetime(d.date,utc=True).map(lambda x:int(x.timestamp()))
    if 'volume' not in d: raise ValueError('OHLCV volume unavailable')
    out=normalize(d[['timestamp','open','high','low','close','volume']].values.tolist(),86400)
    if out.empty: raise ValueError('No completed bars')
    if cache is not None: cache.save('stooq',asset.key,86400,out)
    return out

def fetch_asset(asset,source,cache=None):
    if source=='stooq': return stooq(asset,cache)
    return ingest(asset,source,cache=cache)
