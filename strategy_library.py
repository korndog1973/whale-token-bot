import pandas as pd
from bot import indicators
from candlestick_patterns import detect
from market_structure import structure
from market_regime import regime
from momentum import momentum

def extra_patterns(d):
    span=d.high-d.low; body=(d.close-d.open).abs()
    lower=d[['open','close']].min(axis=1)-d.low
    upper=d.high-d[['open','close']].max(axis=1)
    tol=d.atr*.1
    return pd.DataFrame({'tweezer_bottom':(d.low-d.low.shift()).abs().le(tol)&(d.close>d.open)&(d.close.shift()<d.open.shift()),
      'tweezer_top':(d.high-d.high.shift()).abs().le(tol)&(d.close<d.open)&(d.close.shift()>d.open.shift()),
      'bull_pin':(lower>=2*body)&(lower>=span*.6)&(span>0),
      'bear_pin':(upper>=2*body)&(upper>=span*.6)&(span>0)})
def features(candles,mode='crypto'):
    d=indicators(candles)
    p=detect(d,mode); m=momentum(d); s=structure(d); x=extra_patterns(d)
    return pd.concat([d,p,m,s,x,regime(d).rename('regime')],axis=1)
def strategies(d):
    bull=d.hammer|d.bullish_engulfing|d.morning_star|d.tweezer_bottom|d.bull_pin
    volume=d.relative_volume>=1.5
    whale=d.get('whale_buy',pd.Series(False,index=d.index)).eq(True)
    sell=d.get('whale_sell',pd.Series(False,index=d.index)).eq(True)
    wave=d.get('wave2_candidate',pd.Series(False,index=d.index)).eq(True)
    fib=d.get('fib_support',pd.Series(False,index=d.index)).eq(True)
    return pd.DataFrame({
      'ma_bounce':d.regime.eq('uptrend')&(d.low<=d.sma50*1.02)&(d.close>=d.sma50)&bull&(d.rsi>d.rsi.shift())&volume,
      'momentum_reversal':d.near_support.shift().eq(True)&d.rsi_bull_div.shift().eq(True)&bull.shift().eq(True)&(d.close>d.high.shift())&whale,
      'band_reversal':d.regime.eq('range')&(d.low<=d.bb_lower)&(d.stoch_k<20)&bull,
      'wave3_entry':wave&fib&bull&(d.rsi>d.rsi.shift())&whale,
      'bearish_exit':d.near_resistance&(d.evening_star|d.three_black_crows|d.tweezer_top)&d.rsi_bear_div&sell})
