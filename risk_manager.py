import math
def position_plan(capital,entry,wick,atr,target,risk=.01,fee=.003,slippage=.002,min_rr=2):
    values=(capital,entry,wick,atr,target,risk,fee,slippage,min_rr)
    if not all(math.isfinite(x) for x in values) or not (capital>0 and entry>0 and atr>0 and 0<risk<=.03 and 0<=fee<1 and 0<=slippage<1 and min_rr>0):
        return None
    stop=min(wick-.25*atr,entry-1.5*atr)
    if not 0<stop<entry<target:
        return None
    cost=entry*(1+slippage)*(1+fee)
    loss=cost-stop*(1-slippage)*(1-fee)
    reward=target*(1-slippage)*(1-fee)-cost
    if reward/loss<min_rr:
        return None
    return dict(stop=stop,target=target,units=min(capital*risk/loss,capital/cost),rr=reward/loss)
def trailing_stop(previous,close,atr):
    return max(previous,close-2*atr)
