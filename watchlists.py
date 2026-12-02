"""Spreadsheet watchlists include every scanned asset, even on feed failures."""
from datetime import datetime, timezone


def watchlists(snapshot):
    header = ['Symbol', 'Market', 'Currency', 'Daily close', 'Bar date (UTC)',
              'Daily volume', 'Volume / prior 20 avg', 'High volume (1.5x)',
              'Direction', 'Provider', 'Feed status', 'Scan time (UTC)', 'Session']
    tabs = {name: [header] for name in ('BotMarkets', 'BotCrypto', 'BotHighVolume')}
    for result in snapshot['results']:
        kind, market, symbol, currency = result['asset'].split(':')
        technical = result.get('technical') or {}
        timestamp = result.get('timestamp')
        day = datetime.fromtimestamp(timestamp, timezone.utc).date().isoformat() if timestamp is not None else ''
        ratio = technical.get('volume_vs_prior_20')
        flag = technical.get('high_volume')
        row = [symbol, market, currency, technical.get('close'), day,
               technical.get('daily_volume'), ratio, {True: 'Yes', False: 'No', None: 'N/A'}[flag],
               (result.get('directional') or {}).get('direction'), result.get('provider'),
               result.get('error') or 'OK', snapshot['generated_at'], snapshot.get('sessions')]
        tabs['BotCrypto' if kind == 'crypto' else 'BotMarkets'].append(row)
        if flag:
            tabs['BotHighVolume'].append(row)
    tabs['BotHighVolume'][1:] = sorted(tabs['BotHighVolume'][1:], key=lambda row: -row[6])
    return tabs
