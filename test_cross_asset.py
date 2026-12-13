from datetime import datetime, timedelta, timezone
import pytest
from cross_asset import flows, limits, monitor, summary
from paper_phase5 import advance, new_ledger
from paper_runner import run, UNIVERSE
from telegram_report import report

NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)
STAMP = NOW.isoformat()


@pytest.mark.parametrize("score,fraction,cap", [
    (None, 0, 0), (29.99, 0, 0), (30, .0025, 2), (50, .005, 3),
    (70, .0075, 4), (85, .01, 5), (100, .01, 5), (101, 0, 0)])
def test_limits(score, fraction, cap):
    assert limits(score) == (fraction, cap)


def prices(name, today):
    return {today-timedelta(days=i): 200-i for i in range(100)}


def test_monitor():
    m = monitor(NOW, prices)
    assert m['coverage'] == 27 and len(m['groups']) == 6
    rows = {i['name']: i for i in m['indicators']}
    assert rows['^VIX']['score'] < 50 < rows['QQQ']['score']
    assert rows['QQQ']['day'] == '2026-12-12'
    assert summary(m) in report(dict(cross_asset=m, mode='research_only', order_execution=False,
                                     generated_at=STAMP, successful_assets=0, results=[]))
    assert list(flows('<tr><td>11 Dec 2026</td><td>0</td><td>(1,200.5)</td></tr>'))[0][1] == -1200.5


def test_missing_group_and_stale():
    def broken(name, today):
        if name.startswith('^V') or name == '^MOVE':
            raise TimeoutError
        return prices(name, today)
    m = monitor(NOW, broken)
    assert m['coverage'] == 23 and m['score'] is None and m['cap'] == 0
    assert monitor(NOW, lambda n, d: prices(n, d-timedelta(days=15)))['coverage'] == 0


def signal(symbol, side='LONG'):
    a, provider = next((a, s) for a, s in UNIVERSE if a.symbol == symbol)
    plan = dict(entry_zone=[99, 101], stop=90 if side == 'LONG' else 110,
                targets=[110, 120, 130] if side == 'LONG' else [90, 80, 70])
    return dict(asset=a.key, timestamp=1, provider=provider,
                directional=dict(direction=side, long_score=80, short_score=80, plan=plan))


def scan(score, rows):
    book = new_ledger()
    run(book, dict(generated_at=STAMP, results=rows, cross_asset=dict(score=score, as_of=STAMP)))
    return book


@pytest.mark.parametrize('side', ['LONG', 'SHORT'])
def test_fee_inclusive_risk(side):
    book = scan(50, [signal('BTC', side)])
    t = book['trades'][0]
    advance(book, t, dict(start=STAMP, end=(NOW+timedelta(days=1)).isoformat(),
                          open=100, high=115, low=85, close=100))
    assert t['net'] == pytest.approx(-50)
    assert t['status'] == 'closed'


def test_caps_and_outage():
    rows = [signal(s) for s in ['BTC', 'ETH', 'SOL', 'AAPL', 'GLD']]
    assert len(scan(90, rows)['trades']) == 4
    assert len(scan(30, rows)['trades']) == 2
    assert not scan(29, rows)['trades']
    assert not scan(None, rows)['trades']


def test_missing_monitor_still_exits(monkeypatch):
    import pandas as pd
    import paper_runner
    book = scan(70, [signal('BTC')])
    t = book['trades'][0]
    t['signal_time'] = t['last_bar'] = '2026-12-01T00:00:00+00:00'
    day = int(datetime(2026, 12, 2, tzinfo=timezone.utc).timestamp())
    frame = pd.DataFrame([dict(timestamp=day, open=100, high=101, low=89, close=95)])
    monkeypatch.setattr(paper_runner, 'datetime', type('Clock', (datetime,), {'now': staticmethod(lambda tz: NOW)}))
    run(book, dict(generated_at=STAMP, results=[signal('ETH')]), fetch=lambda *args: frame)
    assert t['status'] == 'closed' and t['net'] == pytest.approx(-75)
    assert len(book['trades']) == 1
