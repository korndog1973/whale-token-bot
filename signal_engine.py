"""Research-only score; caller supplies independently verified confirmations."""
WEIGHTS={'whale':20,'candlestick':15,'trend':15,'structure':10,'momentum':10,'elliott':10,'volume_liquidity':10,'market':5,'security':5}

def combined_score(confirmations, critical_risk=False):
    if critical_risk or confirmations.get('security') is not True:
        return {'blocked':True,'score':None,'coverage':0}
    known={k:v for k,v in confirmations.items() if k in WEIGHTS and isinstance(v,bool)}
    return {'blocked':False,'score':sum(WEIGHTS[k] for k,v in known.items() if v),
            'coverage':sum(WEIGHTS[k] for k in known),'missing':sorted(set(WEIGHTS)-set(known))}
