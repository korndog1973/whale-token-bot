import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from paper_phase5 import new_ledger, candidate, admission, advance, metrics
from slot_study import new_study, observe, settle
import exchange_calendars as calendars

from community_scan import UNIVERSE, RETIRED_CRYPTO
from market_feeds import fetch_with_fallback

def bar_times(asset, timestamp):
    day = datetime.fromtimestamp(int(timestamp), timezone.utc)
    if asset.kind in ('equity', 'etf') and asset.venue in ('NASDAQ', 'NYSE', 'NYSEARCA', 'NYSE American'):
        calendar = calendars.get_calendar('XNYS')
        session = day.date().isoformat()
        if not calendar.is_session(session):
            return None
        return (calendar.session_open(session).to_pydatetime(),
                calendar.session_close(session).to_pydatetime())
    return day, day + timedelta(days=1)


def run(state, snapshot, fetch=fetch_with_fallback):
    assets={a.key:(a,s) for a,s in UNIVERSE}
    position_feeds = {a.key: (a, s) for a, s in RETIRED_CRYPTO}
    position_feeds.update(assets)
    generated = snapshot['generated_at']
    if 'slot_study' not in state:
        state['slot_study'] = new_study(generated)
    study = state['slot_study']
    frames = {}

    def history(a, source):
        if a.key not in frames:
            try:
                frames[a.key] = fetch(a, source)
            except Exception:
                frames[a.key] = None
                print('Paper feed unavailable:', a.key)
        return frames[a.key]

    def study_bar(key, provider, day):
        # Saved signals retain their original market identity if the universe changes.
        from global_market import Asset
        kind, venue, symbol, currency = key.split(':')
        asset, source = position_feeds.get(key, (Asset(symbol, venue, kind, currency, symbol), provider))
        stamp = int(datetime.combine(day, datetime.min.time(), timezone.utc).timestamp())
        window = bar_times(asset, stamp)
        if window is None:
            return None, None
        frame = history(asset, source)
        if frame is None or frame.attrs.get('provider', source) != provider:
            return window, None
        rows = frame[frame.timestamp == stamp]
        if rows.empty:
            return window, None
        b = rows.iloc[-1]
        return window, dict(start=window[0].isoformat(), end=window[1].isoformat(),
                            open=float(b.open), high=float(b.high), low=float(b.low), close=float(b.close))

    before=len(state['events'])
    for t in state['trades']:
        if t['status'] not in ('pending','open'):
            continue
        if t['asset'] not in position_feeds:
            continue
        a,s=position_feeds[t['asset']]
        d = history(a, s)
        if d is None:
            continue
        # Do not mix price series across providers.
        if d.attrs.get('provider',s)!=t.get('provider'):
            print('Paper provider changed:',a.key)
            continue
        first_day = datetime.fromisoformat(t['signal_time']).astimezone(timezone.utc).date()
        first_timestamp = datetime.combine(first_day, datetime.min.time(), timezone.utc).timestamp()
        for b in d[d.timestamp >= first_timestamp].sort_values('timestamp').itertuples():
            window = bar_times(a, b.timestamp)
            if window is None:
                continue
            start, end = window
            if end>datetime.now(timezone.utc):
                continue
            advance(state,t,dict(start=start.isoformat(),end=end.isoformat(),open=b.open,high=b.high,low=b.low,close=b.close))
    rows=sorted(snapshot['results'],key=lambda r:-max((r.get('directional') or {}).get('long_score',0),(r.get('directional') or {}).get('short_score',0)))
    for r in rows:
        if r['asset'] not in assets or not r.get('provider'):
            continue
        trade = candidate(r, generated)
        if trade is None:
            continue
        trade['provider'] = r['provider']
        decision = admission(state, trade)
        observe(study, trade, decision)
        if decision == 'accepted':
            state['trades'].append(trade)
    settle(study, generated, study_bar)
    return state['events'][before:]

if __name__=='__main__':
    p=Path('paper-ledger.json')
    state=json.loads(p.read_text()) if p.exists() else new_ledger()
    snapshot=json.loads(Path('scan-results.json').read_text())
    assert snapshot['order_execution'] is False
    events=run(state,snapshot)
    state['metrics']=metrics(state)
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(state,indent=2,allow_nan=False))
    tmp.replace(p)
    Path('paper-events.json').write_text(json.dumps(events))
