"""Research ranking only; never authorizes orders."""
import math

import pandas as pd
import requests
from global_market import scan
from phase3 import assess
from market_feeds import fetch_asset,fetch_with_fallback,FeedUnavailable

def spot_gold_quote(now):
    response = requests.get('https://api.gold-api.com/price/XAU', timeout=10)
    response.raise_for_status()
    payload = response.json()
    price = float(payload['price'])
    updated = pd.Timestamp(payload['updatedAt'])
    if payload.get('symbol') != 'XAU' or not math.isfinite(price) or price <= 0:
        raise ValueError('Invalid XAU quote')
    if updated.tzinfo is None or not pd.Timedelta(0) <= now - updated <= pd.Timedelta(days=4):
        raise ValueError('Stale or invalid XAU quote timestamp')
    return {'provider': 'gold-api.com', 'price': price, 'unit': 'USD/troy oz',
            'updated_at': updated.isoformat(), 'age_seconds': (now - updated).total_seconds()}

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
            failure = {'asset': asset.key, 'qualified': False, 'ranking_score': None,
                       'error': type(exc).__name__, 'attempts': getattr(exc, 'attempts', [])}
            if (asset.symbol, asset.venue, asset.kind, asset.currency) == (
                'XAUUSD', 'spot', 'commodity_spot', 'USD'
            ):
                try:
                    failure['spot_quote'] = spot_gold_quote(now)
                    failure['analysis_scope'] = 'quote_only'
                except (requests.RequestException, KeyError, TypeError, ValueError) as quote_error:
                    failure['spot_quote_error'] = type(quote_error).__name__
            results.append(failure)
    return sorted(results,key=lambda x:-1 if x['ranking_score'] is None else x['ranking_score'],reverse=True)
