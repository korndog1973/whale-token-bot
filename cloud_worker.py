import os,time,sqlite3,json
import requests
from dashboard_store import watchlist
from historical_data import Cache
from opportunity_scanner import scan_universe
def notify(message):
    token=os.getenv('TELEGRAM_BOT_TOKEN'); chat=os.getenv('TELEGRAM_CHAT_ID')
    if not token or not chat: return False
    r=requests.post(f'https://api.telegram.org/bot{token}/sendMessage',json={'chat_id':chat,'text':message},timeout=15)
    return r.ok and r.json().get('ok') is True
def cycle(root,send=notify):
    results=scan_universe(watchlist(os.path.join(root,'dashboard.db')),Cache(os.path.join(root,'market.db')))
    with sqlite3.connect(os.path.join(root,'worker.db')) as db:
        db.execute('CREATE TABLE IF NOT EXISTS sent(asset TEXT, ts INTEGER, PRIMARY KEY(asset,ts))')
        db.execute('CREATE TABLE IF NOT EXISTS snapshots(ts INTEGER, payload TEXT)')
        db.execute('INSERT INTO snapshots VALUES(?,?)',(int(time.time()),json.dumps(results,default=str)))
        db.execute('DELETE FROM snapshots WHERE ts<?',(int(time.time())-30*86400,))
        for r in results:
            if not r.get('ranking_score') or not r.get('timestamp'): continue
            key=(r['asset'],r['timestamp'])
            if db.execute('SELECT 1 FROM sent WHERE asset=? AND ts=?',key).fetchone(): continue
            try: ok=send(f"Research only: {r['asset']} | {r['candidates']}")
            except (requests.RequestException,ValueError): ok=False
            if ok: db.execute('INSERT OR IGNORE INTO sent VALUES(?,?)',key)
    return results
if __name__=='__main__':
    while True:
        try: cycle(os.getenv('WHALE_DATA_DIR','.'))
        except Exception as exc: print('Scan failed:',type(exc).__name__,flush=True)
        time.sleep(max(900,int(os.getenv('SCAN_SECONDS','3600'))))
