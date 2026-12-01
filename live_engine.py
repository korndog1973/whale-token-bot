import os
import time
import math
import argparse
import pandas as pd
from onchain import poll,security
from live_store import Store
from historical_data import pool,kraken,get
from strategy_library import features,strategies
from risk_manager import position_plan
from bot import telegram

def liquidity(pool_address,mint,minimum=100000):
    a=get(f'https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool_address}',{'include':'base_token,quote_token'})['data']
    ids=[a['relationships'][k]['data']['id'] for k in ('base_token','quote_token')]
    reserve=float(a['attributes']['reserve_in_usd'])
    return mint in [x.removeprefix('solana_') for x in ids] and math.isfinite(reserve) and reserve>=minimum

def signal(hourly,daily):
    if len(hourly)<60 or len(daily)<210: return False
    h=features(hourly); d=features(daily)
    if h.timestamp.iloc[-1]+3600>d.timestamp.iloc[-1]+86400+86400: return False
    if d.timestamp.iloc[-1]+86400>h.timestamp.iloc[-1]+3600: return False
    x=h.iloc[-1]; y=d.iloc[-1]
    return bool(y.close>y.sma200 and y.sma200>d.sma200.iloc[-11] and (x.hammer or x.bullish_engulfing or x.morning_star) and x.rsi>h.rsi.iloc[-2] and x.relative_volume>=1.5 and x.near_support)

def cycle(store,wallet,mint,quote,programs,pool_address,token_side='base'):
    # Historical USD quote for wrapped SOL from closed Kraken hourly bars.
    prices=kraken('SOL',60)
    def price_at(ts):
        p=prices[(prices.timestamp+3600<=ts)&(prices.timestamp+7200>ts)]
        return float(p.close.iloc[-1]) if len(p) else None
    if quote!='So11111111111111111111111111111111111111112': raise ValueError('Only wrapped SOL quote supported')
    for event in poll(wallet,mint,quote,price_at,programs):
        store.record(event)
    threshold=float(os.getenv('WHALE_USD','10000'))
    if not math.isfinite(threshold) or threshold<=0: raise ValueError('Invalid threshold')
    for sig,w,m,side,usd in store.pending(threshold):
        telegram(f'Whale swap candidate: {side} USD {usd:,.0f}\\nMint: {m}\\nWallet: {w}\\nSignature: {sig}')
        store.alerted((sig,w,m))
    safe=security(mint)['safe']
    liquid=liquidity(pool_address,mint)
    h=pool(pool_address,token=token_side,unit='hour'); d=pool(pool_address,token=token_side,unit='day')
    if h.empty or d.empty or time.time()-float(h.timestamp.iloc[-1])-3600>7200: return
    # Only evaluate completed candles; paper fills use last close as a proxy.
    f=features(h); row=f.iloc[-1]; price=float(row.close)
    with store.db() as db:
        positions=db.execute('SELECT id,stop,target FROM paper WHERE mint=? AND status="open"',(mint,)).fetchall()
        cash=db.execute('SELECT cash FROM account WHERE id=1').fetchone()[0]
    for id,stop,target in positions:
        if not safe or not liquid or price<=stop or price>=target or bool(strategies(f).bearish_exit.iloc[-1]):
            store.close_paper(id,price)
    flows=store.flows(mint,int(time.time())-86400)
    if safe and liquid and flows.get('buy',0)>=threshold and flows.get('buy',0)>flows.get('sell',0) and signal(h,d):
        plan=position_plan(cash,price,float(row.low),float(row.atr),float(row.resistance))
        store.open_paper(f'{mint}:{int(row.timestamp)}',mint,price,plan,safe,liquid)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('wallet','mint','pool','program'): p.add_argument('--'+name,required=True,action='append' if name=='program' else 'store')
    p.add_argument('--token-side',choices=['base','quote'],default='base')
    a=p.parse_args()
    cycle(Store(),a.wallet,a.mint,'So11111111111111111111111111111111111111112',set(a.program),a.pool,a.token_side)
