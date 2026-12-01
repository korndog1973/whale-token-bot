import sqlite3
import time
import requests
import pandas as pd
import numpy as np

COLS=['timestamp','open','high','low','close','volume']
PAIRS={'BTC':'XBTUSD','ETH':'ETHUSD','SOL':'SOLUSD'}
def normalize(rows,seconds,now=None):
    d=pd.DataFrame(rows,columns=COLS).apply(pd.to_numeric)
    if not np.isfinite(d.to_numpy()).all() or ((d.low<=0)|(d.high<d[['open','close']].max(axis=1))|(d.low>d[['open','close']].min(axis=1))|(d.volume<0)).any():
        raise ValueError('Invalid OHLCV')
    return d[d.timestamp+seconds<=(time.time() if now is None else now)].drop_duplicates('timestamp',keep='last').sort_values('timestamp').reset_index(drop=True)
def get(url,params):
    r=requests.get(url,params=params,timeout=30); r.raise_for_status(); return r.json()
def kraken(asset,minutes=1440):
    j=get('https://api.kraken.com/0/public/OHLC',{'pair':PAIRS.get(asset,asset),'interval':minutes})
    if j['error']: raise RuntimeError(str(j['error']))
    rows=next(v for k,v in j['result'].items() if k!='last')
    return normalize([[*x[:5],x[6]] for x in rows[:-1]],minutes*60)
def pool(address,token='base',unit='day',aggregate=1,before=None):
    if unit not in ('day','hour','minute') or not address.isalnum(): raise ValueError('Invalid pool')
    params={'aggregate':aggregate,'limit':1000,'currency':'usd','token':token}
    if before is not None: params['before_timestamp']=int(before)
    j=get(f'https://api.geckoterminal.com/api/v2/networks/solana/pools/{address}/ohlcv/{unit}',params)
    return normalize(j['data']['attributes']['ohlcv_list'],aggregate*{'day':86400,'hour':3600,'minute':60}[unit])
def archive(path,minutes):
    d=pd.read_csv(path,header=None,names=COLS+['trades'])
    return normalize(d[COLS].values.tolist(),minutes*60)
class Cache:
    def __init__(self,path='market.db'):
        self.path=path
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE IF NOT EXISTS candles(source TEXT, asset TEXT, seconds INTEGER, timestamp INTEGER, open REAL, high REAL, low REAL, close REAL, volume REAL, PRIMARY KEY(source,asset,seconds,timestamp))')
    def save(self,source,asset,seconds,d):
        with sqlite3.connect(self.path) as db:
            db.executemany('INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?,?,?)',[(source,asset,seconds,int(x[0]),*map(float,x[1:])) for x in normalize(d[COLS].values.tolist(),seconds).values])
    def load(self,source,asset,seconds):
        with sqlite3.connect(self.path) as db:
            return pd.read_sql_query('SELECT timestamp,open,high,low,close,volume FROM candles WHERE source=? AND asset=? AND seconds=? ORDER BY timestamp',db,params=(source,asset,seconds))
