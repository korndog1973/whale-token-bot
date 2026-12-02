"""Decide which exchanges open at a configured schedule slot."""
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import exchange_calendars as calendars

# Cron strings are unique because GitHub identifies the firing schedule by cron.
SLOTS = {
    '0 0 * * *': ('UTC', 0, 0, ('XKRX', 'XTKS')),
    '0 1 * * 1-5': ('UTC', 1, 0, ('XKRX',)),  # Korea's delayed openings
    '30 1 * * 1-5': ('UTC', 1, 30, ('XHKG',)),
    '0 8 * * 1-5': ('Europe/London', 8, 0, ('XLON', 'XETR')),
    '30 9 * * 1-5': ('America/New_York', 9, 30, ('XNYS', 'XTSE')),
}

def sessions(cron, now):
    zone, hour, minute, venues = SLOTS[cron]
    local = now.astimezone(ZoneInfo(zone))
    # A queued job may start after local midnight.
    slot = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if slot > local:
        slot -= timedelta(days=1)
    names = ['Crypto daily close'] if cron == '0 0 * * *' else []
    for venue in venues:
        cal = calendars.get_calendar(venue)
        day = slot.astimezone(cal.tz).date().isoformat()
        if cal.is_session(day) and cal.session_open(day).to_pydatetime() == slot.astimezone(timezone.utc):
            names.append(venue)
    return names

if __name__ == '__main__':
    names = sessions(os.environ['SCAN_CRON'], datetime.now(timezone.utc)) if os.environ.get('SCAN_CRON') else ['On demand']
    with open(os.environ['GITHUB_OUTPUT'], 'a') as output:
        print('sessions=' + ', '.join(names), file=output)
