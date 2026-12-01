"""Small fixed public research universe; scheduled snapshots only."""
import json
from global_market import Asset
from opportunity_scanner import scan_universe
UNIVERSE=[(Asset('AAPL','NASDAQ','equity','USD','aapl.us'),'stooq'),(Asset('SPY','NYSEARCA','etf','USD','spy.us'),'stooq'),(Asset('BTC','Kraken','crypto','USD','XBTUSD'),'kraken'),(Asset('ETH','Kraken','crypto','USD','ETHUSD'),'kraken'),(Asset('SOL','Kraken','crypto','USD','SOLUSD'),'kraken'),(Asset('XAUUSD','spot','commodity_spot','USD','xauusd'),'stooq')]
if __name__=='__main__':
    from datetime import datetime,timezone
    with open('scan-results.json','w') as f:
        json.dump({'generated_at':datetime.now(timezone.utc).isoformat(),'results':scan_universe(UNIVERSE)},f,default=str,indent=2)
