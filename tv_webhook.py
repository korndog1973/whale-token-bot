"""Local HTTP receiver. Deploy behind HTTPS reverse proxy with rate limits."""
import os, re, hmac, json, sqlite3, time, math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def accept(path, payload, secret, dbpath, now=None):
    if not re.fullmatch(r'[a-f0-9]{64}',secret or '') or not hmac.compare_digest(path,'/tv/'+secret):
        return 404
    now=time.time() if now is None else now
    try:
        d=json.loads(payload)
        if not isinstance(d,dict) or set(d)!={'symbol','interval','event','time','price'}: return 400
        if not re.fullmatch(r'[A-Za-z0-9_.!:/-]{1,100}',d['symbol']) or not re.fullmatch(r'[0-9A-Za-z]{1,10}',d['interval']): return 400
        if d['event'] not in ('bull_candidate','bear_warning'): return 400
        if type(d['time']) is not int or abs(now-d['time']/1000)>600: return 400
        if type(d['price']) not in (int,float) or not math.isfinite(d['price']) or d['price']<=0: return 400
    except (ValueError,TypeError,KeyError,OverflowError): return 400
    with sqlite3.connect(dbpath,timeout=1) as db:
        db.execute('CREATE TABLE IF NOT EXISTS tv_alerts(symbol TEXT, interval TEXT, event TEXT, ts INTEGER, price REAL, received INTEGER, PRIMARY KEY(symbol,interval,event,ts))')
        db.execute('INSERT OR IGNORE INTO tv_alerts VALUES(?,?,?,?,?,?)',(d['symbol'],d['interval'],d['event'],d['time'],d['price'],int(now)))
    return 200

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=4096: code=413
            else:
                self.connection.settimeout(2)
                code=accept(self.path,self.rfile.read(n),os.environ['TV_WEBHOOK_SECRET'],os.getenv('TV_DB','tv.db'))
        except (ValueError, OSError, sqlite3.Error, KeyError): code=503
        self.send_response(code); self.end_headers()
if __name__=='__main__':
    if not re.fullmatch(r'[a-f0-9]{64}',os.getenv('TV_WEBHOOK_SECRET','')): raise SystemExit('Configure TV_WEBHOOK_SECRET')
    ThreadingHTTPServer((os.getenv('TV_BIND','127.0.0.1'),8080),Handler).serve_forever()
