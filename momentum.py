import pandas as pd
def momentum(d):
    lo=d.low.rolling(14).min(); hi=d.high.rolling(14).max()
    k=(100*(d.close-lo)/(hi-lo).replace(0,float('nan'))).rolling(3).mean()
    out=pd.DataFrame({'stoch_k':k,'stoch_d':k.rolling(3).mean()})
    for name,osc in [('rsi',d.rsi),('macd',d.macd-d.macd_signal)]:
        for side,price in [('bull',d.low),('bear',d.high)]:
            pivot=price.shift(2)
            extreme=price.rolling(5).min() if side=='bull' else price.rolling(5).max()
            hit=pivot.eq(extreme)
            p=pivot.where(hit); m=osc.shift(2).where(hit)
            prev=p.ffill().shift(); old=m.ffill().shift()
            out[name+'_'+side+'_div']=hit & ((p<prev)&(m>old) if side=='bull' else (p>prev)&(m<old))
    return out
