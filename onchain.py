"""Read-only finalized Solana RPC and conservative swap classification."""
import os
from decimal import Decimal
import requests

def rpc(method,params):
    response=requests.post(os.getenv('SOLANA_RPC_URL','https://api.mainnet-beta.solana.com'),json={'jsonrpc':'2.0','id':1,'method':method,'params':params},timeout=25)
    response.raise_for_status()
    data=response.json()
    if 'error' in data: raise RuntimeError('RPC error')
    return data['result']

def classify(tx,wallet,mint,quote_mint,quote_usd,programs):
    # Require a successful finalized transaction fetched by caller, signer and
    # explicitly configured swap program. Reject ambiguous multi-asset changes.
    if not tx or not tx.get('meta') or tx['meta'].get('err') is not None or not tx.get('blockTime'): return None
    msg=tx['transaction']['message']; meta=tx['meta']
    if not any(isinstance(k,dict) and k.get('pubkey')==wallet and k.get('signer') for k in msg['accountKeys']): return None
    instructions=msg['instructions']+[i for group in meta.get('innerInstructions') or [] for i in group['instructions']]
    if not any(i.get('programId') in programs for i in instructions): return None
    def totals(rows):
        result={}
        for b in rows:
            if b.get('owner')==wallet:
                m=b['mint']; a=b['uiTokenAmount']
                result[m]=result.get(m,Decimal(0))+Decimal(a['amount']).scaleb(-a['decimals'])
        return result
    pre=totals(meta.get('preTokenBalances',[])); post=totals(meta.get('postTokenBalances',[]))
    delta={m:post.get(m,0)-pre.get(m,0) for m in pre.keys()|post.keys()}
    delta={m:v for m,v in delta.items() if v}
    if set(delta)!={mint,quote_mint} or delta[mint]*delta[quote_mint]>=0: return None
    price=Decimal(str(quote_usd))
    if not price.is_finite() or price<=0: return None
    return dict(signature=tx['transaction']['signatures'][0],wallet=wallet,mint=mint,side='buy' if delta[mint]>0 else 'sell',usd=float(abs(delta[quote_mint])*price),timestamp=tx['blockTime'],quote_mint=quote_mint)

def poll(wallet,mint,quote_mint,price_at,programs,limit=20):
    signatures=rpc('getSignaturesForAddress',[wallet,{'limit':limit,'commitment':'finalized'}])
    for s in reversed(signatures):
        if s.get('err') is not None: continue
        tx=rpc('getTransaction',[s['signature'],{'encoding':'jsonParsed','commitment':'finalized','maxSupportedTransactionVersion':0}])
        if not tx or not tx.get('blockTime'): continue
        price=price_at(tx['blockTime'])
        if price is None: continue
        event=classify(tx,wallet,mint,quote_mint,price,programs)
        if event: yield event

def security(mint,max_top10=.5):
    a=rpc('getAccountInfo',[mint,{'encoding':'jsonParsed','commitment':'finalized'}])['value']
    if not a or a['owner']!='TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA': return {'safe':False,'reason':'unsupported token program'}
    parsed=a['data']['parsed']
    if parsed['type']!='mint': return {'safe':False}
    info=parsed['info']; supply=int(info['supply'])
    largest=rpc('getTokenLargestAccounts',[mint,{'commitment':'finalized'}])['value']
    fraction=sum(int(x['amount']) for x in largest[:10])/supply if supply else 1
    return {'safe':info['mintAuthority'] is None and info['freezeAuthority'] is None and fraction<=max_top10,'mint_authority':info['mintAuthority'],'freeze_authority':info['freezeAuthority'],'top10_account_fraction':fraction}
