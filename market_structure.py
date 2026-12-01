import numpy as np
import pandas as pd

def structure(candles, window=20):
    if window<2:
        raise ValueError('window must be >=2')
    c=candles.close.astype(float)
    support=candles.low.shift().rolling(window).min()
    resistance=candles.high.shift().rolling(window).max()
    slope=c.shift().rolling(window).apply(lambda x: np.polyfit(np.arange(len(x)),x,1)[0],raw=True)
    return pd.DataFrame({'support':support,'resistance':resistance,'trend_slope':slope,
        'near_support':(c>=support)&(c<=support*1.02),
        'near_resistance':(c<=resistance)&(c>=resistance*.98),
        'breakout':c>resistance,'breakdown':c<support})
