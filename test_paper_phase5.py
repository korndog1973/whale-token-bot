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


def test_us_session_replays_preopen_signal_without_filling_after_open_signal():
    from datetime import datetime, timezone
    from global_market import Asset
    from paper_runner import bar_times

    def stamp(date):
        return datetime.fromisoformat(date).replace(tzinfo=timezone.utc).timestamp()

    stock = Asset('TEST', 'NASDAQ', 'equity', 'USD', 'TEST')
    start, end = bar_times(stock, stamp('2026-12-01'))
    assert (start.hour, start.minute, end.hour) == (14, 30, 21)
    for hour, expected in [(8, 'open'), (16, 'pending')]:
        ledger = new_ledger()
        queue(ledger, row(), f'2026-12-01T{hour:02}:00:00+00:00')
        trade = ledger['trades'][0]
        advance(ledger, trade, dict(start=start.isoformat(), end=end.isoformat(),
                                     open=100, high=105, low=99, close=102))
        assert trade['status'] == expected
    assert bar_times(stock, stamp('2026-11-26')) is None
    assert bar_times(stock, stamp('2026-11-27'))[1].hour == 18
    crypto = Asset('BTC', 'Kraken', 'crypto', 'USD', 'XBTUSD')
    assert bar_times(crypto, stamp('2026-12-01'))[0].hour == 0
