import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from paper_phase5 import new_ledger, candidate, admission, advance, metrics
from paper_exit_study import update_research
from roach_bot import start as start_roach, remember as remember_roach, refresh as refresh_roach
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


def exposure_group(asset):
    kind, _, symbol, _ = asset.split(':')
    if kind == 'crypto':
        return 'crypto'
    if symbol in {'QQQ', 'MSFT', 'NVDA', 'AAPL', 'AMD', 'AVGO', 'GOOGL', 'META', 'AMZN', 'TSLA'}:
        return 'technology'
    if symbol in {'GLD', 'GC=F', 'XAUUSD', 'SLV', 'SI=F'}:
        return 'metals'
    if symbol in {'USO', 'CL=F', 'BZ=F'}:
        return 'oil'
    return asset


def risk_admission(state, trade, snapshot):
    from cross_asset import limits
    decision = admission(state, trade)
    if decision != 'accepted':
        return decision
    monitor = snapshot.get('cross_asset') or {}
    score = monitor.get('score')
    if not isinstance(score, (float, int)) or isinstance(score, bool) or not monitor.get('as_of'):
        return 'risk unavailable'
    age = datetime.fromisoformat(snapshot['generated_at']) - datetime.fromisoformat(monitor['as_of'])
    if not timedelta(0) <= age <= timedelta(hours=1):
        return 'risk stale'
    fraction, cap = limits(score)
    active = [t for t in state['trades'] if t['status'] in ('pending', 'open')]
    if len(active) >= cap:
        return 'risk cap'
    group = exposure_group(trade['asset'])
    if sum(exposure_group(t['asset']) == group for t in active) >= 2:
        return 'group cap'
    trade.update(risk_fraction=fraction, appetite_score=score)
    return 'accepted'


def run(state, snapshot, fetch=fetch_with_fallback):
    assets={a.key:(a,s) for a,s in UNIVERSE}
    position_feeds = {a.key: (a, s) for a, s in RETIRED_CRYPTO}
    position_feeds.update(assets)
    generated = snapshot['generated_at']
    roach = start_roach(state, generated)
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
    state['last_admissions'] = {}
    rows=sorted(snapshot['results'],key=lambda r:-max((r.get('directional') or {}).get('long_score',0),(r.get('directional') or {}).get('short_score',0)))
    for r in rows:
        if r['asset'] not in assets or not r.get('provider'):
            continue
        trade = candidate(r, generated)
        if trade is None:
            continue
        trade['provider'] = r['provider']
        # Keep the original fixed-risk slot experiment independent.
        observe(study, trade, admission(state, trade))
        decision = risk_admission(state, trade, snapshot)
        counts = state['last_admissions']
        counts[decision] = counts.get(decision, 0) + 1
        if decision == 'accepted':
            state['trades'].append(trade)
            remember_roach(roach, trade, r)
    refresh_roach(roach, state, generated)
    settle(study, generated, study_bar)
    return state['events'][before:]

if __name__=='__main__':
    p=Path('paper-ledger.json')
    state=json.loads(p.read_text()) if p.exists() else new_ledger()
    snapshot=json.loads(Path('scan-results.json').read_text())
    assert snapshot['order_execution'] is False
    events=run(state,snapshot)
    state['metrics']=metrics(state)
    update_research(state, snapshot['generated_at'])
    tmp=p.with_suffix('.tmp')
    tmp.write_text(json.dumps(state,indent=2,allow_nan=False))
    tmp.replace(p)
    Path('paper-events.json').write_text(json.dumps(events))
