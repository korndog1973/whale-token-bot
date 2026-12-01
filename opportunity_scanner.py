"""Research ranking only; never authorizes orders."""
import math

import pandas as pd
import requests
from global_market import scan
from phase3 import assess
from phase4 import assess_direction
from market_feeds import fetch_asset,fetch_with_fallback,FeedUnavailable

def gold_api_quote():
    response = requests.get('https://api.gold-api.com/price/XAU', timeout=10)
    response.raise_for_status()
    payload = response.json()
    if payload.get('symbol') != 'XAU':
        raise ValueError('Unexpected quote symbol')
    return payload['price'], payload['updatedAt']

def xaus_quote():
    response = requests.get('https://xaus.com/api/v1/spot', params={'compact': 1}, timeout=10)
    response.raise_for_status()
    payload = response.json()
    if payload['data_state']['status'] == 'unavailable':
        raise ValueError('Provider reports unavailable quote')
    return payload['spot_usd_oz'], payload['data_state']['as_of']

def spot_gold_quote(now):
    errors = []
    for provider, fetch in (('gold-api.com', gold_api_quote), ('xaus.com', xaus_quote)):
        try:
            raw_price, raw_timestamp = fetch()
            price = float(raw_price)
            updated = pd.Timestamp(raw_timestamp)
            if not math.isfinite(price) or price <= 0:
                raise ValueError('Invalid price')
            checked_at = pd.Timestamp.now(tz='UTC') if now is None else now
            age = checked_at - updated if updated.tzinfo is not None else pd.NaT
            if pd.isna(age) or not pd.Timedelta(0) <= age <= pd.Timedelta(days=4):
                raise ValueError('Timestamp outside freshness window')
            return {'provider': provider, 'price': price, 'unit': 'USD/troy oz',
                    'updated_at': updated.isoformat(), 'age_seconds': age.total_seconds()}
        except requests.RequestException as exc:
            status = getattr(exc.response, 'status_code', None)
            errors.append(f'{provider}: HTTP {status}' if status else f'{provider}: {type(exc).__name__}')
        except (KeyError, TypeError, ValueError) as exc:
            reason = str(exc) if str(exc) in (
                'Unexpected quote symbol', 'Provider reports unavailable quote',
                'Invalid price', 'Timestamp outside freshness window',
            ) else 'Invalid quote payload'
            errors.append(f'{provider}: {reason}')
    raise ValueError(' | '.join(errors))

def scan_universe(universe,cache=None,now=None):
    quote_as_of = None if now is None else pd.Timestamp(now)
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
            result['directional']=assess_direction(d,asset.kind)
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
                    failure['spot_quote'] = spot_gold_quote(quote_as_of)
                    failure['analysis_scope'] = 'quote_only'
                except (requests.RequestException, KeyError, TypeError, ValueError) as quote_error:
                    failure['spot_quote_error'] = str(quote_error)
            results.append(failure)
    return sorted(results,key=lambda x:-1 if x['ranking_score'] is None else x['ranking_score'],reverse=True)
