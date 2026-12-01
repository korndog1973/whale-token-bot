"""Explicit, experimental OHLC pattern rules. Closed candles only."""
import numpy as np
import pandas as pd

def detect(candles, mode='classic'):
    if mode not in ('classic','crypto'):
        raise ValueError('Unknown mode')
    o,h,l,c=(candles[k].astype(float) for k in ('open','high','low','close'))
    if not np.isfinite(np.column_stack([o,h,l,c])).all() or ((l<=0)|(h<o)|(h<c)|(l>o)|(l>c)).any():
        raise ValueError('Invalid OHLC')
    b=(c-o).abs(); hi=np.maximum(o,c); lo=np.minimum(o,c)
    span=h-l; up=c>o; dn=c<o
    small=b<=span*.3; doji=b<=span*.1
    long=b>=span*.6
    upper=h-hi; lower=lo-l
    trend=c.shift(1)-c.shift(6)
    rising=trend>0; falling=trend<0
    p=lambda x,n=1:x.shift(n)
    gapup=(l>p(h)) if mode=='classic' else (lo>=p(hi)-p(span)*.1)
    gapdn=(h<p(l)) if mode=='classic' else (hi<=p(lo)+p(span)*.1)
    hammer=(lower>=2*b)&(upper<=b*.5)&(b>0)
    inverted=(upper>=2*b)&(lower<=b*.5)&(b>0)
    engulf=(hi>=p(hi))&(lo<=p(lo))&(b>p(b))
    inside=(hi<p(hi))&(lo>p(lo))
    mid=(p(o)+p(c))/2
    morning=p(dn,2)&p(long,2)&p(small)&p(gapdn)&up&long&gapup&(c>(p(o,2)+p(c,2))/2)
    evening=p(up,2)&p(long,2)&p(small)&p(gapup)&dn&long&gapdn&(c<(p(o,2)+p(c,2))/2)
    soldiers=up&p(up)&p(up,2)&long&p(long)&p(long,2)&(c>p(c))&(p(c)>p(c,2))&(o>=p(o))&(o<=p(c))&(p(o)>=p(o,2))&(p(o)<=p(c,2))
    crows=dn&p(dn)&p(dn,2)&long&p(long)&p(long,2)&(c<p(c))&(p(c)<p(c,2))&(o<=p(o))&(o>=p(c))&(p(o)<=p(o,2))&(p(o)>=p(c,2))
    strikeup=up&p(dn)&p(dn,2)&p(dn,3)&(p(c)<p(c,2))&(p(c,2)<p(c,3))&(o<=p(c))&(c>p(h,3))
    strikedn=dn&p(up)&p(up,2)&p(up,3)&(p(c)>p(c,2))&(p(c,2)>p(c,3))&(o>=p(c))&(c<p(l,3))
    rules={
      'hammer':hammer&falling,'hanging_man':hammer&rising,
      'inverted_hammer':inverted&falling,'shooting_star':inverted&rising,
      'bullish_engulfing':up&p(dn)&engulf&p(falling),'bearish_engulfing':dn&p(up)&engulf&p(rising),
      'morning_star':morning&p(falling,2),'evening_star':evening&p(rising,2),
      'morning_doji_star':morning&p(doji)&p(falling,2),'evening_doji_star':evening&p(doji)&p(rising,2),
      'three_white_soldiers':soldiers&p(falling,2),'three_black_crows':crows&p(rising,2),
      'piercing_line':up&p(dn)&(o<p(l) if mode=='classic' else o<=p(c))&(c>mid)&(c<p(o))&p(falling),
      'dark_cloud_cover':dn&p(up)&(o>p(h) if mode=='classic' else o>=p(c))&(c<mid)&(c>p(o))&p(rising),
      'bullish_harami':up&p(dn)&inside&p(falling),'bearish_harami':dn&p(up)&inside&p(rising),
      'bullish_abandoned_baby':morning&p(doji)&p(falling,2),'bearish_abandoned_baby':evening&p(doji)&p(rising,2),
      'bullish_three_line_strike':strikeup,'bearish_three_line_strike':strikedn,
      'doji':doji,'long_legged_doji':doji&(upper>=span*.35)&(lower>=span*.35),
      'spinning_top':small&~doji&(upper>b)&(lower>b),
      'inside_bar':(h<p(h))&(l>p(l)), 'outside_bar':(h>p(h))&(l<p(l)),
      'harami_cross':inside&doji,'marubozu':(b>=span*.95)&(b>0),
      'rising_window':gapup,'falling_window':gapdn,
      'two_black_gapping':dn&p(dn)&p(gapdn)&(c<p(c))&(o<p(o))&p(rising,2)}
    return pd.DataFrame(rules,index=c.index).fillna(False).astype(bool)

BULLISH={'hammer','inverted_hammer','bullish_engulfing','morning_star','morning_doji_star','three_white_soldiers','piercing_line','bullish_harami','bullish_abandoned_baby','bullish_three_line_strike','rising_window'}
BEARISH={'hanging_man','shooting_star','bearish_engulfing','evening_star','evening_doji_star','three_black_crows','dark_cloud_cover','bearish_harami','bearish_abandoned_baby','bearish_three_line_strike','falling_window','two_black_gapping'}
