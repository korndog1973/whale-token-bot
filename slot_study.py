"""Forward paper experiment. Settle whole UTC days so markets share one clock."""
from copy import deepcopy
from datetime import date, datetime, timedelta, timezone

from paper_phase5 import admission, advance, enter, metrics, new_ledger


def new_study(at):
    return dict(started=at, next_day=at[:10], signals=[], waiting=[],
                reserved=new_ledger(), at_open=new_ledger(), blocked=[])


def observe(study, trade, decision):
    key = (trade['asset'], trade['signal_bar'])
    for item in reversed(study['signals']):
        if (item['asset'], item['signal_bar']) == key:
            if decision == 'accepted' and item['decision'] != 'accepted' and 'later_accepted_at' not in item:
                item['later_accepted_at'] = trade['signal_time']
            return
    if decision == 'duplicate':
        return
    study['signals'].append(dict(**deepcopy(trade), decision=decision))


def active(book):
    return [t for t in book['trades'] if t['status'] in ('pending', 'open')]


def fill_open(book, asset, provider, bar):
    pending = [t for t in active(book) if t['status'] == 'pending' and
               (t['asset'], t['provider']) == (asset, provider) and t['signal_time'] <= bar['start']]
    for t in pending:
        if sum(p['status'] == 'open' for p in book['trades']) >= 5:
            t['status'] = 'slots full at open'
        else:
            enter(book, t, bar['open'], bar['start'], bar['end'])


def settle_day(study, signals, bars):
    books = [study['reserved'], study['at_open']]
    times = sorted({s['signal_time'] for s in signals} |
                   {b[k] for b in bars.values() for k in ('start', 'end')})
    for at in sorted(times, key=datetime.fromisoformat):
        for (asset, provider), bar in bars.items():
            if bar['end'] == at:
                for book in books + study['blocked']:
                    for t in active(book):
                        if t['status'] == 'open' and (t['asset'], t['provider']) == (asset, provider):
                            advance(book, t, bar)
        opening = [(key, b) for key, b in bars.items() if b['start'] == at]
        for book in books + study['blocked']:
            priorities = {(t['asset'], t['provider']): (-t['score'], t['signal_time'], t['asset'])
                          for t in active(book) if t['status'] == 'pending'}
            for key, bar in sorted(opening, key=lambda pair: priorities.get(pair[0], (0, '', ''))):
                fill_open(book, *key, bar)
        for s in sorted((s for s in signals if s['signal_time'] == at), key=lambda s: (-s['score'], s['asset'])):
            for book in books:
                if admission(book, s, reserve_slots=book is books[0]) == 'accepted':
                    book['trades'].append(deepcopy(s))
            if s['decision'] == 'slots full':
                isolated = new_ledger()
                isolated['trades'].append(deepcopy(s))
                study['blocked'].append(isolated)


def settle(study, as_of, get_bar):
    day = date.fromisoformat(study['next_day'])
    # Date labels for the in-progress UTC day may still lack completed daily bars.
    while day < datetime.fromisoformat(as_of).astimezone(timezone.utc).date():
        signals = [s for s in study['signals'] if s['signal_time'][:10] == day.isoformat()]
        needed = list(signals)
        for book in [study['reserved'], study['at_open']] + study['blocked']:
            needed.extend(active(book))
        bars = {}
        missing = []
        for key in sorted({(s['asset'], s['provider']) for s in needed}):
            window, bar = get_bar(*key, day)
            if window is None or not any(
                (s['asset'], s['provider']) == key and s['signal_time'] <= window[0].isoformat()
                for s in needed
            ):
                continue
            if bar is None:
                missing.append(key[0])
            else:
                bars[key] = bar
        study['waiting'] = missing
        if missing:
            break
        settle_day(study, signals, bars)
        daily = {}
        for name in ('reserved', 'at_open'):
            book = study[name]
            book['metrics'] = metrics(book)
            daily[name] = round(book['cash'] - book['initial'], 2)
        study.setdefault('daily', {})[day.isoformat()] = daily
        day += timedelta(days=1)
        study['next_day'] = day.isoformat()
