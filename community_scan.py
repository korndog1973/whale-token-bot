"""Small fixed public research universe; scheduled snapshots only."""
import json
from global_market import Asset
from opportunity_scanner import scan_universe
UNIVERSE=[(Asset('AAPL','NASDAQ','equity','USD','aapl.us'),'stooq'),(Asset('SPY','NYSEARCA','etf','USD','spy.us'),'stooq'),(Asset('BTC','Kraken','crypto','USD','XBTUSD'),'kraken'),(Asset('ETH','Kraken','crypto','USD','ETHUSD'),'kraken'),(Asset('SOL','Kraken','crypto','USD','SOLUSD'),'kraken'),(Asset('XAUUSD','spot','commodity_spot','USD','xauusd'),'stooq')]
def snapshot(scanner=scan_universe):
    from datetime import datetime,timezone
    rows=scanner(UNIVERSE)
    allowed=('asset','timestamp','regime','candidates','ranking_score','error','provider','attempts')
    results=[dict({k:r[k] for k in allowed if k in r},qualified=False) for r in rows]
    return {'schema_version':1,'generated_at':datetime.now(timezone.utc).isoformat(),
            'mode':'research_only','order_execution':False,
            'successful_assets':sum('error' not in r for r in results),
            'results':results}
if __name__=='__main__':
    with open('scan-results.json','w') as f:
        json.dump(snapshot(),f,default=str,indent=2,allow_nan=False)
