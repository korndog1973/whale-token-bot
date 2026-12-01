from paper_phase5 import new_ledger, queue, advance, metrics

def row(score=85):
    return dict(asset='equity:NASDAQ:TEST:USD',timestamp=1,directional=dict(direction='LONG',long_score=score,plan=dict(entry_zone=[99,101],stop=90,targets=[110,120,130])))

def bar(day,o,h,l,c):
    return dict(start=f'2026-12-{day:02d}T00:00:00+00:00',end=f'2026-12-{day+1:02d}T00:00:00+00:00',open=o,high=h,low=l,close=c)

def test_threshold_duplicate():
    l=new_ledger()
    assert not queue(l,row(76),'2026-12-01T12:00:00+00:00')
    assert queue(l,row(),'2026-12-01T12:00:00+00:00')
    assert not queue(l,row(),'2026-12-01T12:00:00+00:00')

def test_stop_first_and_no_retroactive_fill():
    l=new_ledger()
    queue(l,row(),'2026-12-01T12:00:00+00:00')
    t=l['trades'][0]
    advance(l,t,bar(1,100,130,89,100))
    assert t['status']=='pending'
    advance(l,t,bar(2,100,130,89,100))
    assert t['status']=='closed'
    assert [e['kind'] for e in l['events']]==['ENTRY','SL']
    assert abs(metrics(l)['net_profit']+100)<1e-8

def test_partial_targets():
    l=new_ledger()
    queue(l,row(),'2026-12-01T12:00:00+00:00')
    t=l['trades'][0]
    advance(l,t,bar(2,100,105,99,104))
    advance(l,t,bar(3,105,111,104,110))
    assert t['stop']==100
    advance(l,t,bar(4,111,131,109,130))
    assert t['status']=='closed'
    assert t['hits']==[0,1,2]
    assert metrics(l)['win_rate']==1
    assert metrics(l)['net_profit']>0
