"""Explicit-symbol public daily data adapters; provider terms apply."""
import io,re,time,os
import lzma
import struct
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
    if asset.kind == 'commodity_spot':
        d['volume'] = 0
    if 'volume' not in d: raise ValueError('OHLCV volume unavailable')
    out=normalize(d[['timestamp','open','high','low','close','volume']].values.tolist(),86400)
    if out.empty: raise ValueError('No completed bars')
    if cache is not None: cache.save('stooq',asset.key,86400,out)
    return out

def dukascopy_spot(origin='https://datafeed.dukascopy.com'):
    year = pd.Timestamp.now(tz='UTC').year
    rows = []
    for archive_year in (year - 1, year):
        url = f'{origin}/datafeed/XAUUSD/{archive_year}/BID_candles_day_1.bi5'
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        year_start = int(pd.Timestamp(year=archive_year, month=1, day=1, tz='UTC').timestamp())
        for offset, opening, close, low, high, activity in struct.iter_unpack(
            '>5If', lzma.decompress(response.content)
        ):
            if activity > 0 and offset < 366 * 86400:
                rows.append([year_start + offset, opening / 1000, high / 1000,
                             low / 1000, close / 1000, 0])
    return normalize(rows, 86400)

def algospecial_spot(now):
    end = now.normalize() - pd.Timedelta(days=2)
    rows = []
    for _window in range(14):
        start = end - pd.Timedelta(days=29)
        response = requests.get('https://www.algospecial.com/api/ohlc.php', params={
            'symbol': 'XAUUSD', 'tf': 'D1', 'from': start.date().isoformat(),
            'to': end.date().isoformat(),
        }, timeout=12)
        response.raise_for_status()
        payload = response.json()
        if payload.get('symbol') != 'XAUUSD' or payload.get('timeframe') != 'D1':
            raise ValueError('Unexpected spot instrument or timeframe')
        for bar in payload['data']:
            date = pd.to_datetime(bar['Timestamp'], format='%Y.%m.%d %H:%M:%S', utc=True).normalize()
            if start <= date <= end:
                rows.append([int(date.timestamp()), bar['Open'], bar['High'], bar['Low'], bar['Close'], 0])
        if not rows:
            raise ValueError('No recent spot bars')
        end = start - pd.Timedelta(days=1)
    return normalize(rows, 86400, now.timestamp())

def fetch_asset(asset,source,cache=None):
    if source=='stooq': return stooq(asset,cache)
    if source=='yahoo': return yahoo(asset)
    return ingest(asset,source,cache=cache)

# Explicit fallback mappings; never substitute futures or ETFs for spot gold.
YAHOO={s:s for s in ('AAPL','SPY','MSFT','NVDA','QQQ','^KS11','^HSI','GLD','SLV','USO','EWJ','EWG','^GSPC','^N225','^FTSE','GC=F','SI=F','CL=F')}
YAHOO.update({s:s for s in ('SHOP.TO','RY.TO','7203.T','9984.T','SAP.DE','ASML.AS','HSBA.L','BHP.AX','0700.HK','RELIANCE.NS','HG=F','NG=F','ZW=F','ZC=F')})
YAHOO.update({s:s for s in ('UMAC','GOOGL','AMZN','AMD','TSLA','META','AVGO','BZ=F','PL=F','PA=F','ZS=F')})
YAHOO['DXY']='DX-Y.NYB'
YAHOO['XAUUSD']='XAUUSD=X'
PRICE_ONLY={'index','commodity_spot'}

CRYPTO={'BTC':'BTC-USD','ETH':'ETH-USD','SOL':'SOL-USD'}
def coinbase(asset):
    product=CRYPTO[asset.symbol]
    r=requests.get(f'https://api.exchange.coinbase.com/products/{product}/candles',params={'granularity':86400},timeout=25)
    r.raise_for_status()
    return normalize([[t,o,h,l,c,v] for t,l,h,o,c,v in r.json()],86400)
def yahoo(asset):
    if asset.kind == 'crypto' and asset.venue == 'Yahoo':
        symbol = {'GRVT': 'GRVT-USD', 'BP': 'BP39686-USD'}[asset.symbol]
    else:
        symbol = YAHOO[asset.symbol]
    r=requests.get(f'https://query1.finance.yahoo.com/v8/finance/chart/{symbol}',params={'range':'2y','interval':'1d'},headers={'User-Agent':'Mozilla/5.0'},timeout=25)
    r.raise_for_status()
    d=r.json()['chart']['result'][0]
    q=d['indicators']['quote'][0]
    if asset.kind in PRICE_ONLY:
        q['volume']=[0 if v is None else v for v in q.get('volume',[None]*len(d['timestamp']))]
    rows=zip(d['timestamp'],q['open'],q['high'],q['low'],q['close'],q['volume'])
    # Use UTC date labels, discard current day conservatively.
    return normalize([[int(t)//86400*86400,o,h,l,c,v] for t,o,h,l,c,v in rows if None not in (t,o,h,l,c,v)],86400)
class FeedUnavailable(RuntimeError):
    def __init__(self,attempts):
        super().__init__('All configured feeds unavailable')
        self.attempts=attempts
def fetch_with_fallback(asset,source,cache=None,now=None):
    now=pd.Timestamp.now(tz='UTC') if now is None else pd.Timestamp(now)
    providers=[(source,lambda:fetch_asset(asset,source,cache))]
    if source=='kraken' and asset.kind=='crypto' and asset.currency=='USD' and asset.venue=='Kraken' and asset.symbol in CRYPTO:
        providers.append(('coinbase',lambda:coinbase(asset)))
    if source=='stooq' and asset.currency=='USD' and (asset.symbol,asset.venue,asset.kind,asset.provider_symbol.lower()) in [('AAPL','NASDAQ','equity','aapl.us'),('SPY','NYSEARCA','etf','spy.us'),('XAUUSD','spot','commodity_spot','xauusd')]:
        providers.append(('yahoo',lambda:yahoo(asset)))
        if asset.kind == 'commodity_spot':
            providers.append(('dukascopy_spot_bid', dukascopy_spot))
            providers.append(('dukascopy_web_spot_bid', lambda: dukascopy_spot('https://www.dukascopy.com')))
            providers.append(('algospecial_spot', lambda: algospecial_spot(now)))
    attempts=[]
    for name,fn in providers:
        try:
            d=fn()
            if len(d)<201: raise ValueError('Insufficient history')
            age=(now-pd.to_datetime(d.timestamp.iloc[-1],unit='s',utc=True)).total_seconds()
            if not 0<=age<=7*86400: raise ValueError('Stale or future bars')
            if asset.kind not in PRICE_ONLY and not (d.volume>0).any(): raise ValueError('No positive volume')
            d.attrs['provider']=name
            d.attrs['attempts']=attempts
            return d
        except Exception as exc:
            status=getattr(getattr(exc,'response',None),'status_code',None)
            attempts.append({'provider':name,'error':type(exc).__name__,'http_status':status,'reason':str(exc) if isinstance(exc,ValueError) and str(exc) in ('Insufficient history','Stale or future bars','No positive volume','OHLCV volume unavailable') else None})
    raise FeedUnavailable(attempts)
