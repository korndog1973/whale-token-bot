import numpy as np
import pandas as pd
def regime(d):
    slope=d.sma200.diff(10)
    width=(d.bb_upper-d.bb_lower)/d.close
    compressed=width<width.shift().rolling(100).quantile(.2)
    extreme=d.atr/d.close>.10
    return pd.Series(np.select([extreme,compressed,(d.adx>=25)&(slope>0)&(d.close>d.sma200),(d.adx>=25)&(slope<0)&(d.close<d.sma200),d.adx<20],['extreme','compression','uptrend','downtrend','range'],default='unknown'),index=d.index)
