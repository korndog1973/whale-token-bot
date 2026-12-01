from risk_manager import position_plan
CATEGORIES={'trend':{'sma','ema','adx'},'momentum':{'rsi','stochastic','macd'},'volatility':{'bands','atr'},'participation':{'volume','obv'},'structure':{'support','fibonacci','elliott'},'blockchain':{'whale'},'timing':{'candle'}}
def qualify(confirmations,security,liquidity,capital,entry,wick,atr,target):
    # One selected indicator per category, never count duplicates.
    selected={}
    for category,choices in CATEGORIES.items():
        active=[k for k in sorted(choices) if confirmations.get(k) is True]
        if active: selected[category]=active[0]
    required={'trend','momentum','participation','structure','timing'}
    if security is not True or liquidity is not True or not required.issubset(selected):
        return {'qualified':False,'categories':selected}
    plan=position_plan(capital,entry,wick,atr,target)
    return {'qualified':plan is not None,'categories':selected,'plan':plan}
