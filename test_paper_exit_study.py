from math import isclose

from paper_exit_study import report, stop_audit, update_research
from paper_phase5 import advance, new_ledger

START = '2026-12-21T00:00:00+00:00'


def simulate(side='LONG', stop_first=False, second='stop'):
    state = new_ledger()
    sign = 1 if side == 'LONG' else -1
    t = dict(asset='equity:NASDAQ:TEST:USD', side=side, signal_time=START,
             last_bar=START, status='pending', stop=100-sign*10,
             original_stop=100-sign*10, zone=[99,101],
             targets=[100+sign*x for x in (15,25,40)], hits=[], net=0)
    state['trades'].append(t)

    def send(day, o, a, b, c):
        px = lambda x: 100+sign*x
        advance(state, t, dict(start=f'2026-12-{day}T00:00:00+00:00',
                  end=f'2026-12-{day+1}T00:00:00+00:00', open=px(o),
                  high=max(px(a),px(b)), low=min(px(a),px(b)), close=px(c)))

    send(22, 0, -5, 10, 5)
    if stop_first:
        send(23, -14, -15, -8, -10)
    else:
        send(23, 5, 1, 16, 14)
        if second == 'stop':
            send(24, 5, -1, 10, 2)
        elif second == 'target':
            send(24, 15, 5, 41, 40)
    return state


def test_gap_stop_same_result_for_both_arms():
    for side in ('LONG', 'SHORT'):
        check_gap_stop(side)


def check_gap_stop(side):
    ledger = simulate(side, stop_first=True)
    audit, = stop_audit(ledger)
    assert isclose(audit['adverse_gap_per_unit'], 4.)
    assert audit['additional_loss_after_fees'] > 0
    r = report(ledger, START)
    assert r['matched_closed'] == 1
    assert r['baseline_tp1_25'] == r['variant_tp1_50']
    assert isclose(r['baseline_tp1_25']['net'], ledger['trades'][0]['net'])


def test_partial_exit_helps_on_reversal_but_hurts_on_follow_through():
    for ending, helps in [('stop', True), ('target', False)]:
        ledger = simulate(second=ending)
        r = report(ledger, START)
        assert r['matched_closed'] == 1
        assert r['excluded'] == 0
        original, variant = r['baseline_tp1_25']['net'],r['variant_tp1_50']['net']
        assert isclose(original, ledger['trades'][0]['net'])
        assert (variant > original) == helps
    assert stop_audit(simulate())[0]['stop'] == 100


def test_study_is_prospective_idempotent_and_does_not_touch_main_ledger():
    ledger = simulate(second=None)
    trades, events, cash = ledger['trades'][:],ledger['events'][:],ledger['cash']
    assert report(ledger, START)['active'] == 1
    update_research(ledger, '2026-12-25T00:00:00+00:00')
    update_research(ledger, '2026-12-26T00:00:00+00:00')
    assert ledger['exit_study']['started'] == '2026-12-25T00:00:00+00:00'
    assert ledger['exit_study']['active'] == 0
    assert ledger['exit_study']['matched_closed'] == 0
    assert (ledger['trades'],ledger['events'],ledger['cash']) == (trades,events,cash)
