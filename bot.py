import os
import requests
import pandas as pd
import numpy as np

def indicators(candles):
    d = candles.copy()
    c, h, l, v = (d[k].astype(float) for k in ('close','high','low','volume'))
    for n in (50,200):
        d[f'sma{n}'] = c.rolling(n).mean()
    for n in (9,21,55):
        d[f'ema{n}'] = c.ewm(span=n,adjust=False,min_periods=n).mean()
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    d['rsi'] = (100-100/(1+gain/loss)).mask((gain==0)&(loss==0),50)
    d['macd'] = c.ewm(span=12,adjust=False,min_periods=12).mean()-c.ewm(span=26,adjust=False,min_periods=26).mean()
    d['macd_signal'] = d.macd.ewm(span=9,adjust=False,min_periods=9).mean()
    mid = c.rolling(20).mean()
    sd = c.rolling(20).std(ddof=0)
    d['bb_upper'], d['bb_lower'] = mid+2*sd, mid-2*sd
    tr = pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    d['atr'] = tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    up, down = h.diff(), -l.diff()
    plus = 100*up.where((up>down)&(up>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()/d.atr
    minus = 100*down.where((down>up)&(down>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()/d.atr
    d['adx'] = (100*(plus-minus).abs()/(plus+minus)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    d['obv'] = (np.sign(c.diff()).fillna(0)*v).cumsum()
    d['relative_volume'] = v/v.shift().rolling(20).mean().replace(0,np.nan)
    d['anchored_vwap'] = (((h+l+c)/3)*v).cumsum()/v.cumsum().replace(0,np.nan)
    return d

def whale_alert(event, threshold=None):
    threshold = float(os.getenv('WHALE_USD','10000')) if threshold is None else threshold
    return event.get('side') in ('buy','sell') and event.get('usd',0)>=threshold

def telegram(message):
    token, chat = os.getenv('TELEGRAM_BOT_TOKEN'), os.getenv('TELEGRAM_CHAT_ID')
    if not token or not chat:
        raise RuntimeError('Telegram credentials missing')
    try:
        response = requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':message},timeout=15)
        if not response.ok or not response.json().get('ok'):
            raise RuntimeError('Telegram rejected message')
    except requests.RequestException:
        raise RuntimeError('Telegram request failed') from None

def solana_signatures(address, limit=20):
    response = requests.post(os.getenv('SOLANA_RPC_URL','https://api.mainnet-beta.solana.com'),json={'jsonrpc':'2.0','id':1,'method':'getSignaturesForAddress','params':[address,{'limit':limit,'commitment':'finalized'}]},timeout=20)
    response.raise_for_status()
    data = response.json()
    if 'error' in data:
        raise RuntimeError('Solana RPC error')
    return data['result']

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('csv',help='Chronological closed OHLCV candles; daily for 200-day SMA')
    args = parser.parse_args()
    print(indicators(pd.read_csv(args.csv)).tail(1).to_string(index=False))
