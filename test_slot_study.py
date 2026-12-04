from datetime import datetime, timedelta, timezone
from copy import deepcopy

from paper_phase5 import candidate
from slot_study import new_study, observe, settle

START = '2026-12-01T12:00:00+00:00'
END = '2026-12-03T02:00:00+00:00'


def setup():
    study = new_study(START)
    for i in range(7):
        row = dict(asset=f'crypto:demo:C{i}:USD', timestamp=1,
                   directional=dict(direction='LONG', long_score=99-i,
                                    plan=dict(entry_zone=[98, 102], stop=80, targets=[120, 140, 160])))
        trade = candidate(row, START)
        trade['provider'] = 'demo'
        for _ in range(2):
            observe(study, trade, 'accepted' if i < 5 else 'slots full')
    return study


def bars(asset, provider, day):
    start = datetime.combine(day, datetime.min.time(), timezone.utc)
    end = start + timedelta(days=1)
    price = 105 if ':C0:' in asset else 100
    return (start, end), dict(start=start.isoformat(), end=end.isoformat(),
                              open=price, high=price+2, low=price-1, close=price)


def test_slots_compete_at_open_and_retries_are_idempotent():
    study = setup()
    settle(study, END, bars)
    reserved, at_open = study['reserved'], study['at_open']
    assert len(study['signals']) == 7
    assert sum(t['status']=='open' for t in reserved['trades']) == 4
    assert sum(t['status']=='open' for t in at_open['trades']) == 5
    assert at_open['trades'][5]['status'] == 'open'
    assert at_open['trades'][6]['status'] == 'slots full at open'
    assert [b['trades'][0]['status'] for b in study['blocked']] == ['open','open']
    saved = deepcopy(study)
    settle(study, END, bars)
    assert study == saved


def test_missing_day_is_retried_before_later_days():
    study = setup()
    settle(study, END, lambda *args: (bars(*args)[0], None))
    assert study['next_day'] == '2026-12-02' and len(study['waiting']) == 7
    settle(study, END, bars)
    assert not study['waiting'] and study['next_day'] == '2026-12-03'
