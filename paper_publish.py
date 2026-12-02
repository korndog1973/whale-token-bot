import json, os
from pathlib import Path
from telegram_report import send
from watchlists import watchlists

def sync(state, snapshot=None):
    credential=os.getenv('GOOGLE_SHEETS_CREDENTIALS')
    sheet=os.getenv('GOOGLE_SHEET_ID')
    if not credential or not sheet:
        print('Sheets not configured')
        return
    from google.oauth2.service_account import Credentials
    from google.auth.transport.requests import AuthorizedSession
    cred=Credentials.from_service_account_info(json.loads(credential),scopes=['https://www.googleapis.com/auth/spreadsheets'])
    session=AuthorizedSession(cred)
    base='https://sheets.googleapis.com/v4/spreadsheets/'+sheet
    def put(tab, rows):
        # Dedicated bot-owned tabs; never overwrite the user's original ledger.
        response=session.post(base+'/values/'+tab+'!A:Z:clear',json={},timeout=30)
        response.raise_for_status()
        response=session.put(base+'/values/'+tab+'!A1',params={'valueInputOption':'RAW'},json={'values':rows},timeout=30)
        response.raise_for_status()
    def table(items):
        keys=list(dict.fromkeys(k for item in items for k in item))
        return [keys]+[[json.dumps(item[k]) if isinstance(item.get(k),(dict,list)) else item.get(k,'') for k in keys] for item in items] if keys else [['No records']]
    put('BotOverview',[['Metric','Value']]+[[k,json.dumps(v) if isinstance(v,dict) else v if v is not None else 'Pending'] for k,v in state['metrics'].items()])
    put('BotTrades',table(state['trades']))
    put('BotEvents',table(state['events']))
    if snapshot is not None:
        tabs = watchlists(snapshot)
        metadata = session.get(base, params={'fields': 'sheets.properties.title'}, timeout=30)
        metadata.raise_for_status()
        existing = {s['properties']['title'] for s in metadata.json()['sheets']}
        additions = [{'addSheet': {'properties': {'title': name}}} for name in tabs if name not in existing]
        if additions:
            response = session.post(base + ':batchUpdate', json={'requests': additions}, timeout=30)
            response.raise_for_status()
        for name, rows in tabs.items():
            put(name, rows)

if __name__=='__main__':
    state=json.loads(Path('paper-ledger.json').read_text())
    events=json.loads(Path('paper-events.json').read_text())
    m=state['metrics']
    if events:
        lines=['Whale Token Bot | Phase 5 PAPER ONLY']
        for e in events:
            lines.append(f"{e['asset']} {e['kind']} @ {e['price']:.6g} | net USD {e['net']:+.2f} | {e['bar_end']}")
        lines.append(f"Realized balance: USD {m['realized_balance']:.2f}")
        send('\n'.join(lines))
    try:
        sync(state, json.loads(Path('scan-results.json').read_text()))
    except Exception:
        raise SystemExit('Sheets sync failed; check authorization and bot tab names') from None
