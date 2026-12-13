"""Paper-only portfolio core. No broker or exchange order methods."""
import math

FEE = .0015

def new_ledger():
    return dict(initial=10000., cash=10000., trades=[], events=[], peak=10000., drawdown=0.)

def candidate(row, generated_at):
    q = row.get('directional') or {}
    side = q.get('direction')
    p = q.get('plan')
    asset = row['asset']
    if row.get('error') or not asset.endswith(':USD') or side not in ('LONG','SHORT') or not p:
        return None
    score = q.get(side.lower()+'_score',0)
    if score <= 76:
        return None
    return dict(asset=asset,side=side,score=score,signal_bar=row['timestamp'],
        signal_time=generated_at,zone=p['entry_zone'],stop=p['stop'],original_stop=p['stop'],
        targets=p['targets'],status='pending',last_bar=generated_at,hits=[],net=0.)


def admission(ledger, trade, reserve_slots=True):
    trades = ledger['trades']
    if any(t['asset'] == trade['asset'] and t['signal_bar'] == trade['signal_bar'] for t in trades):
        return 'duplicate'
    active = [t for t in trades if t['status'] in ('open', 'pending')]
    if any(t['asset'] == trade['asset'] for t in active):
        return 'asset active'
    if reserve_slots and len(active) >= 5:
        return 'slots full'
    return 'accepted'


def queue(ledger, row, generated_at):
    trade = candidate(row, generated_at)
    if trade is None or admission(ledger, trade) != 'accepted':
        return False
    ledger['trades'].append(trade)
    return True

def enter(ledger, t, o, start, bar_end):
    s = 1 if t['side'] == 'LONG' else -1
    if not t['zone'][0]<=o<=t['zone'][1]:
        t['status']='expired'
        return
    risk=s*(o-t['stop'])
    if risk<=0 or any(s*(v-o)<=0 for v in t['targets']):
        t['status']='expired'
        return
    reserved=sum(x.get('remaining',0)*x.get('entry',0) for x in ledger['trades'] if x['status']=='open')
    qty=min(max(0,ledger['cash'])*min(.01, max(0., t.get('risk_fraction', .01)))/(risk+FEE*(o+t['stop'])),
            max(0,ledger['cash']-reserved)/(o*(1+FEE)))
    if qty<=0:
        t['status']='expired'
        return
    fee=qty*o*FEE
    t.update(status='open',entry=o,entry_time=start,quantity=qty,remaining=qty,net=-fee)
    ledger['cash']-=fee
    ledger['events'].append(dict(asset=t['asset'], signal_time=t['signal_time'], kind='ENTRY',
                                 bar_end=bar_end, price=o, quantity=qty, net=-fee))


def advance(ledger,t,bar):
    """Bar has ISO UTC start/end, open/high/low/close; completed bars only.
    Enter at subsequent open inside zone; never infer intrabar entry order."""
    if t['status'] not in ('pending','open') or bar['start'] < t['signal_time'] or bar['end']<=t['last_bar']:
        return
    t['last_bar']=bar['end']
    o,h,l,c=(float(bar[k]) for k in ('open','high','low','close'))
    if not all(math.isfinite(x) and x>0 for x in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:
        raise ValueError('Invalid candle')
    s=1 if t['side']=='LONG' else -1
    def event(kind,price,qty,net):
        ledger['events'].append(dict(asset=t['asset'],signal_time=t['signal_time'],kind=kind,
            bar_end=bar['end'],price=price,quantity=qty,net=net))
    if t['status']=='pending':
        enter(ledger, t, o, bar['start'], bar['end'])
        if t['status'] != 'open':
            return
    def exit_part(kind,price,qty):
        net=qty*(s*(price-t['entry'])-price*FEE)
        t['net']+=net
        ledger['cash']+=net
        t['remaining']-=qty
        event(kind,price,qty,net)
        if t['remaining']<=t['quantity']*1e-9:
            t.update(status='closed',remaining=0.,exit_time=bar['end'])
    def stopped():
        return l<=t['stop'] if s==1 else h>=t['stop']
    if stopped():
        exit_part('SL',min(o,t['stop']) if s==1 else max(o,t['stop']),t['remaining'])
    else:
        for i,target in enumerate(t['targets']):
            if i in t['hits']:
                continue
            if not (h>=target if s==1 else l<=target):
                break
            exit_part('TP'+str(i+1),target,t['remaining'] if i==2 else t['quantity']*.25)
            t['hits'].append(i)
            if i==0:
                t['stop']=t['entry']
                if stopped() and t['status']=='open':
                    exit_part('SL',t['stop'],t['remaining'])
                    break
    ledger['peak']=max(ledger['peak'],ledger['cash'])
    ledger['drawdown']=max(ledger['drawdown'],(ledger['peak']-ledger['cash'])/ledger['peak'])

def metrics(ledger):
    closed=[t for t in ledger['trades'] if t['status']=='closed']
    return dict(realized_balance=ledger['cash'],net_profit=ledger['cash']-ledger['initial'],
        closed=len(closed),win_rate=sum(t['net']>0 for t in closed)/len(closed) if closed else None,
        realized_drawdown=ledger['drawdown'],
        target_hits={str(i+1):sum(i in t['hits'] for t in ledger['trades']) for i in range(3)})
