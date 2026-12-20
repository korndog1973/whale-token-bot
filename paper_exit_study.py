"""Paired, paper-only comparison. Never changes entry rules, sizing, or orders."""
from math import isclose

from paper_phase5 import FEE

BASE_TP1 = .25
TEST_TP1 = .50


def stop_audit(ledger):
    """Explain recorded stops using the stop in effect before each fill."""
    trades = {(t['asset'], t['signal_time']): t for t in ledger['trades']}
    first_hits = set()
    result = []
    for e in ledger['events']:
        key = (e['asset'], e['signal_time'])
        if e['kind'] == 'TP1':
            first_hits.add(key)
        if e['kind'] != 'SL' or key not in trades:
            continue
        t = trades[key]
        stop = t['entry'] if key in first_hits else t['original_stop']
        direction = 1 if t['side'] == 'LONG' else -1
        adverse = max(0., direction * (stop - e['price']))
        result.append(dict(asset=e['asset'], bar_end=e['bar_end'], stop=stop,
                           fill=e['price'], adverse_gap_per_unit=adverse,
                           additional_loss_after_fees=adverse * e['quantity'] * (1-direction*FEE),
                           trade_net=t['net']))
    return result


def _summary(flows):
    # Daily/session bar-end grouping avoids artificial intrabar drawdowns.
    total = peak = drawdown = 0.
    for stamp in sorted(flows):
        total += flows[stamp]
        peak = max(peak, total)
        drawdown = max(drawdown, peak - total)
    return dict(net=total, realized_drawdown_dollars=drawdown)


def report(ledger, started):
    """Replay quantities, not fills: both arms share entries, stops and dates.

    Fixed baseline quantities isolate exit allocation. No compounding, funding,
    or mark-to-market drawdown. Only matched, fully closed trades enter results.
    """
    by_trade = {}
    for e in ledger['events']:
        if e['signal_time'] >= started:
            by_trade.setdefault((e['asset'], e['signal_time']), []).append(e)
    active = matched = 0
    baseline, variant, excluded = {}, {}, 0
    for t in ledger['trades']:
        events = by_trade.get((t['asset'], t['signal_time']), [])
        if t['signal_time'] < started:
            continue
        if t['status'] == 'open':
            active += 1
            continue
        if t['status'] != 'closed':
            continue
        if not events or events[0]['kind'] != 'ENTRY':
            excluded += 1
            continue
        size = events[0]['quantity']
        remaining = size
        candidate = []
        for e in events:
            k, q = e['kind'], e['quantity']
            if q <= 0 or size <= 0:
                break
            if k == 'ENTRY' and not candidate:
                new_q = q
            elif k == 'TP1' and isclose(q, size*BASE_TP1):
                new_q = size*TEST_TP1
            elif k == 'TP2' and isclose(q, size*.25):
                new_q = size*.25
            elif k in ('TP3', 'SL'):
                new_q = remaining
            else:
                break
            if k != 'ENTRY':
                remaining -= new_q
            candidate.append((e['bar_end'], e['net'], e['net'] * new_q/q))
        exits = sum(e['quantity'] for e in events[1:])
        if len(candidate) != len(events) or not isclose(exits, size) or not isclose(remaining, 0., abs_tol=1e-10):
            excluded += 1
            continue
        matched += 1
        for stamp, old, new in candidate:
            baseline[stamp] = baseline.get(stamp, 0.) + old
            variant[stamp] = variant.get(stamp, 0.) + new
    return dict(started=started, matched_closed=matched, active=active, excluded=excluded,
                baseline_tp1_25=_summary(baseline), variant_tp1_50=_summary(variant))


def update_research(ledger, generated):
    started = (ledger.get('exit_study') or {}).get('started', generated)
    ledger['exit_study'] = report(ledger, started)
    ledger['stop_audit'] = stop_audit(ledger)
