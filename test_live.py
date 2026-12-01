from onchain import classify
from live_store import Store

def tx():
    def b(m,a): return {'owner':'w','mint':m,'uiTokenAmount':{'amount':str(a),'decimals':0}}
    return {'blockTime':123,'transaction':{'signatures':['s'],'message':{'accountKeys':[{'pubkey':'w','signer':True}],'instructions':[{'programId':'dex'}]}},'meta':{'err':None,'preTokenBalances':[b('q',100)],'postTokenBalances':[b('q',50),b('m',10)]}}
def test_classify():
    e=classify(tx(),'w','m','q',200,{'dex'})
    assert e['side']=='buy' and e['usd']==10000
    assert classify(tx(),'w','m','q',200,{'other'}) is None
    t=tx(); t['meta']['err']='failed'
    assert classify(t,'w','m','q',200,{'dex'}) is None
def test_store(tmp_path):
    path=str(tmp_path/'live.db'); s=Store(path)
    e=classify(tx(),'w','m','q',200,{'dex'})
    assert s.record(e) and not s.record(e)
    assert Store(path).flows('m',0)=={'buy':10000}
    assert len(s.pending(10000))==1
    s.alerted(('s','w','m'))
    assert not s.pending(10000)
    p={'units':10,'stop':9,'target':15}
    assert not s.open_paper('x','m',10,p,None,True)
    assert s.open_paper('x','m',10,p,True,True)
    assert not s.open_paper('y','m',10,p,True,True)
    assert Store(path).close_paper('x',12)
    assert not s.close_paper('x',12)
