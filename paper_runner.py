import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from paper_phase5 import new_ledger, queue, advance, metrics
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
    before=len(state['events'])
    for t in state['trades']:
        if t['status'] not in ('pending','open'):
            continue
        if t['asset'] not in position_feeds:
            continue
        a,s=position_feeds[t['asset']]
        try:
            d=fetch(a,s)
        except Exception:
            print('Paper feed unavailable:',a.key)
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
        if queue(state,r,snapshot['generated_at']):
            state['trades'][-1]['provider']=r['provider']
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
