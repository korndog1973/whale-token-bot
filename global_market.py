"""Research-only multi-asset ingestion. Explicit provider symbols, no order API."""
from dataclasses import dataclass
import pandas as pd
import math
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
    volume_available=asset.kind not in ('index','commodity_spot') and bool((candles.volume>0).any())
    fields=('close','sma50','sma200','ema9','ema21','ema55','rsi','macd','macd_signal','bb_upper','bb_lower','atr','adx','obv','relative_volume','anchored_vwap','support','resistance')
    technical={}
    for k in fields:
        v=float(row[k])
        technical[k]=v if math.isfinite(v) and (volume_available or k not in ('obv','relative_volume','anchored_vwap')) else None
    closes = candles.loc[candles.timestamp <= row.timestamp, 'close'].tail(2)
    previous = float(closes.iloc[0]) if len(closes) == 2 else 0
    technical['daily_change_pct'] = ((technical['close'] - previous) / abs(previous) * 100
                                     if technical['close'] is not None and previous and math.isfinite(previous) else None)
    recent = candles.volume.tail(21)
    baseline = recent.iloc[:-1].mean() if len(recent) == 21 and recent.notna().all() else 0
    ratio = float(recent.iloc[-1] / baseline) if volume_available and baseline > 0 else None
    technical['daily_volume'] = float(recent.iloc[-1]) if volume_available and pd.notna(recent.iloc[-1]) else None
    technical['volume_vs_prior_20'] = ratio
    technical['high_volume'] = ratio >= 1.5 if ratio is not None else None
    technical['macd_histogram']=technical['macd']-technical['macd_signal'] if technical['macd'] is not None and technical['macd_signal'] is not None else None
    return {'technical':technical,'volume_available':volume_available,'bars':len(d),'analysis_scope':'price_only' if not volume_available else 'ohlcv','asset':asset.key,'timestamp':int(row.timestamp),'regime':row.regime,
            'candidates':[k for k,v in s.items() if bool(v)] if volume_available else [],
            'security':None,'liquidity':None,'qualified':False}

def research(asset,candles,**kwargs):
    if asset.kind not in ('equity','crypto','etf','index','commodity_spot'):
        raise ValueError('Futures require contract-aware simulation')
    if asset.kind=='index': raise ValueError('Index is not directly tradable')
    return ranked_walk_forward(candles,**kwargs)
