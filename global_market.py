"""Research-only multi-asset ingestion. Explicit provider symbols, no order API."""
from dataclasses import dataclass
import pandas as pd
from historical_data import kraken,pool,normalize,Cache
from strategy_library import features,strategies
from portfolio import ranked_walk_forward

@dataclass(frozen=True)
class Asset:
    symbol: str
    venue: str
    kind: str
    currency: str
    provider_symbol: str
    @property
    def key(self):
        return f'{self.kind}:{self.venue}:{self.symbol}:{self.currency}'

def csv_bars(path,seconds):
    d=pd.read_csv(path)
    cols=['timestamp','open','high','low','close','volume']
    return normalize(d[cols].values.tolist(),seconds)

def ingest(asset,source,seconds=86400,path=None,cache=None):
    if source=='csv':
        d=csv_bars(path,seconds)
    elif source=='kraken' and asset.kind=='crypto' and seconds%60==0:
        d=kraken(asset.provider_symbol,seconds//60)
    elif source=='geckoterminal' and asset.kind=='crypto' and seconds in (60,3600,86400):
        d=pool(asset.provider_symbol,unit={60:'minute',3600:'hour',86400:'day'}[seconds])
    else:
        raise ValueError('Unsupported provider or interval')
    if cache is not None: cache.save(source,asset.key,seconds,d)
    return d

def scan(asset,candles):
    d=features(candles)
    if d.empty: return None
    s=strategies(d).iloc[-1]
    row=d.iloc[-1]
    return {'asset':asset.key,'timestamp':int(row.timestamp),'regime':row.regime,
            'candidates':[k for k,v in s.items() if bool(v)],
            'security':None,'liquidity':None,'qualified':False}

def research(asset,candles,**kwargs):
    if asset.kind not in ('equity','crypto','etf','index','commodity_spot'):
        raise ValueError('Futures require contract-aware simulation')
    if asset.kind=='index': raise ValueError('Index is not directly tradable')
    return ranked_walk_forward(candles,**kwargs)
