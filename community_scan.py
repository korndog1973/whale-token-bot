"""Small fixed public research universe; scheduled snapshots only."""
import json
import os
from global_market import Asset
from opportunity_scanner import scan_universe
UNIVERSE=[(Asset('AAPL','NASDAQ','equity','USD','aapl.us'),'stooq'),(Asset('SPY','NYSEARCA','etf','USD','spy.us'),'stooq'),(Asset('BTC','Kraken','crypto','USD','XBTUSD'),'kraken'),(Asset('ETH','Kraken','crypto','USD','ETHUSD'),'kraken'),(Asset('SOL','Kraken','crypto','USD','SOLUSD'),'kraken'),(Asset('XAUUSD','spot','commodity_spot','USD','xauusd'),'stooq')]
UNIVERSE += [(Asset(sym,venue,kind,currency,sym),'yahoo') for sym,venue,kind,currency in [
('UMAC','NYSE American','equity','USD'),
('MSFT','NASDAQ','equity','USD'),('NVDA','NASDAQ','equity','USD'),('QQQ','NASDAQ','etf','USD'),
('GLD','NYSEARCA','etf','USD'),('SLV','NYSEARCA','etf','USD'),('USO','NYSEARCA','etf','USD'),
('EWJ','NYSEARCA','etf','USD'),('EWG','NYSEARCA','etf','USD'),
('^KS11','KRX','index','KRW'),('^HSI','Hong Kong','index','HKD'),
('^GSPC','S&P','index','USD'),('^N225','Tokyo','index','JPY'),('^FTSE','London','index','GBP'),
('GC=F','COMEX','futures_continuous','USD'),('SI=F','COMEX','futures_continuous','USD'),('CL=F','NYMEX','futures_continuous','USD')]]
UNIVERSE += [(Asset(symbol, 'Kraken', 'crypto', 'USD', symbol+'USD'), 'kraken')
             for symbol in ('HYPE', 'AVAX', 'DRV', 'LINK', 'XRP')]
UNIVERSE += [(Asset(sym,venue,kind,currency,sym),'yahoo') for sym,venue,kind,currency in [
('SHOP.TO','Toronto','equity','CAD'),('RY.TO','Toronto','equity','CAD'),
('7203.T','Tokyo','equity','JPY'),('9984.T','Tokyo','equity','JPY'),
('SAP.DE','Xetra','equity','EUR'),('ASML.AS','Amsterdam','equity','EUR'),
('HSBA.L','London','equity','GBP'),('BHP.AX','ASX','equity','AUD'),
('0700.HK','Hong Kong','equity','HKD'),('RELIANCE.NS','NSE','equity','INR'),
('HG=F','COMEX','futures_continuous','USD'),('NG=F','NYMEX','futures_continuous','USD'),
('ZW=F','CBOT','futures_continuous','USD'),('ZC=F','CBOT','futures_continuous','USD')]]
UNIVERSE += [(Asset(s,'Kraken','crypto','USD',s+'USD'),'kraken') for s in ('LTC','ATOM','UNI')]
UNIVERSE += [(Asset(s, 'Kraken', 'crypto', 'USD', s+'USD'), 'kraken')
             for s in ('ZEC', 'XLM', 'AAVE', 'NEAR', 'FIL')]
UNIVERSE += [(Asset(s, 'NASDAQ', 'equity', 'USD', s), 'yahoo')
             for s in ('GOOGL', 'AMZN', 'AMD', 'TSLA', 'META', 'AVGO')]
UNIVERSE += [(Asset(s, venue, 'futures_continuous', currency, s), 'yahoo')
             for s, venue, currency in [('BZ=F', 'NYMEX', 'USD'), ('PL=F', 'NYMEX', 'USD'),
                                        ('PA=F', 'NYMEX', 'USD'), ('ZS=F', 'CBOT', 'US cents')]]

UNIVERSE += [(Asset(symbol, 'Yahoo', 'crypto', 'USD', ticker), 'yahoo')
             for symbol, ticker in [('GRVT', 'GRVT-USD'), ('BP', 'BP39686-USD')]]

# Existing paper trades keep their original feed until they close.
RETIRED_CRYPTO = [(Asset(symbol, 'Kraken', 'crypto', 'USD', symbol+'USD'), 'kraken')
                  for symbol in ('ADA', 'DOT', 'DOGE', 'BCH', 'ALGO')]

def snapshot(scanner=scan_universe, whale_scanner=None):
    from binance_whales import snapshot as binance_snapshot
    if whale_scanner is None:
        whale_scanner = binance_snapshot
    from datetime import datetime,timezone
    rows=scanner(UNIVERSE)
    allowed=('asset','timestamp','regime','candidates','ranking_score','error','provider','attempts','technical','volume_available','bars','analysis_scope','score_components','reversal','weekly_confirmation','risk','historical_validation','spot_quote','spot_quote_error','directional')
    results=[dict({k:r[k] for k in allowed if k in r},qualified=False) for r in rows]
    return {'schema_version':2,'generated_at':datetime.now(timezone.utc).isoformat(),
            'sessions':os.getenv('SCAN_SESSIONS','On demand'), 'mode':'research_only','order_execution':False,
            'successful_assets':sum('error' not in r for r in results),
            'results':results, 'binance_whales':whale_scanner()}
if __name__=='__main__':
    from datetime import datetime, timezone
    from cross_asset import monitor
    data = snapshot()
    now = datetime.now(timezone.utc)
    data['cross_asset'] = monitor(now)
    data['generated_at'] = datetime.now(timezone.utc).isoformat()
    with open('scan-results.json','w') as f:
        json.dump(data,f,default=str,indent=2,allow_nan=False)
