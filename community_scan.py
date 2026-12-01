"""Small fixed public research universe; scheduled snapshots only."""
import json
from global_market import Asset
from opportunity_scanner import scan_universe
UNIVERSE=[(Asset('AAPL','NASDAQ','equity','USD','aapl.us'),'stooq'),(Asset('SPY','NYSEARCA','etf','USD','spy.us'),'stooq'),(Asset('BTC','Kraken','crypto','USD','XBTUSD'),'kraken'),(Asset('ETH','Kraken','crypto','USD','ETHUSD'),'kraken'),(Asset('SOL','Kraken','crypto','USD','SOLUSD'),'kraken'),(Asset('XAUUSD','spot','commodity_spot','USD','xauusd'),'stooq')]
UNIVERSE += [(Asset(sym,venue,kind,currency,sym),'yahoo') for sym,venue,kind,currency in [
('MSFT','NASDAQ','equity','USD'),('NVDA','NASDAQ','equity','USD'),('QQQ','NASDAQ','etf','USD'),
('GLD','NYSEARCA','etf','USD'),('SLV','NYSEARCA','etf','USD'),('USO','NYSEARCA','etf','USD'),
('EWJ','NYSEARCA','etf','USD'),('EWG','NYSEARCA','etf','USD'),
('^GSPC','S&P','index','USD'),('^N225','Tokyo','index','JPY'),('^FTSE','London','index','GBP'),
('GC=F','COMEX','futures_continuous','USD'),('SI=F','COMEX','futures_continuous','USD'),('CL=F','NYMEX','futures_continuous','USD')]]
UNIVERSE += [(Asset(symbol, 'Kraken', 'crypto', 'USD', symbol+'USD'), 'kraken')
             for symbol in ('ADA', 'AVAX', 'DOT', 'LINK', 'XRP')]
def snapshot(scanner=scan_universe):
    from datetime import datetime,timezone
    rows=scanner(UNIVERSE)
    allowed=('asset','timestamp','regime','candidates','ranking_score','error','provider','attempts','technical','volume_available','bars','analysis_scope','score_components','reversal','weekly_confirmation','risk','historical_validation','spot_quote','spot_quote_error','directional')
    results=[dict({k:r[k] for k in allowed if k in r},qualified=False) for r in rows]
    return {'schema_version':2,'generated_at':datetime.now(timezone.utc).isoformat(),
            'mode':'research_only','order_execution':False,
            'successful_assets':sum('error' not in r for r in results),
            'results':results}
if __name__=='__main__':
    with open('scan-results.json','w') as f:
        json.dump(snapshot(),f,default=str,indent=2,allow_nan=False)
