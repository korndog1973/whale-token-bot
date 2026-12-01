import sqlite3
import time
import math
import json
class Store:
    def __init__(self,path='live.db'):
        self.path=path
        with self.db() as db:
            db.executescript("""CREATE TABLE IF NOT EXISTS events(signature TEXT,wallet TEXT,mint TEXT,side TEXT,usd REAL,ts INTEGER,seen INTEGER,alerted INTEGER DEFAULT 0,PRIMARY KEY(signature,wallet,mint));
CREATE TABLE IF NOT EXISTS paper(id TEXT PRIMARY KEY,mint TEXT,entry REAL,units REAL,stop REAL,target REAL,status TEXT,exit REAL);
CREATE TABLE IF NOT EXISTS account(id INTEGER PRIMARY KEY CHECK(id=1),cash REAL);
INSERT OR IGNORE INTO account VALUES(1,10000);
""")
    def db(self): return sqlite3.connect(self.path)
    def record(self,e):
        with self.db() as db:
            return db.execute('INSERT OR IGNORE INTO events(signature,wallet,mint,side,usd,ts,seen) VALUES(?,?,?,?,?,?,?)',(e['signature'],e['wallet'],e['mint'],e['side'],e['usd'],e['timestamp'],int(time.time()))).rowcount==1
    def flows(self,mint,since):
        with self.db() as db:
            return dict(db.execute('SELECT side,SUM(usd) FROM events WHERE mint=? AND ts>=? GROUP BY side',(mint,since)))
    def pending(self,threshold):
        with self.db() as db:
            return db.execute('SELECT signature,wallet,mint,side,usd FROM events WHERE alerted=0 AND usd>=? ORDER BY ts',(threshold,)).fetchall()
    def alerted(self,key):
        with self.db() as db: db.execute('UPDATE events SET alerted=1 WHERE signature=? AND wallet=? AND mint=?',key)
    def open_paper(self,id,mint,entry,plan,safe,liquid):
        if safe is not True or liquid is not True or not plan: return False
        units,stop,target=(plan[k] for k in ('units','stop','target'))
        if not all(math.isfinite(x) for x in (entry,units,stop,target)) or not (0<stop<entry<target and units>0): return False
        cost=entry*units*1.002*1.003
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM paper WHERE id=? OR (mint=? AND status="open")',(id,mint)).fetchone(): return False
            if db.execute('UPDATE account SET cash=cash-? WHERE id=1 AND cash>=?',(cost,cost)).rowcount!=1: return False
            db.execute('INSERT INTO paper VALUES(?,?,?,?,?,?,"open",NULL)',(id,mint,entry,units,stop,target))
            return True
    def close_paper(self,id,price):
        if not math.isfinite(price) or price<=0: return False
        with self.db() as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT units FROM paper WHERE id=? AND status="open"',(id,)).fetchone()
            if not row: return False
            db.execute('UPDATE paper SET status="closed",exit=? WHERE id=?',(price,id))
            db.execute('UPDATE account SET cash=cash+? WHERE id=1',(row[0]*price*.998*.997,))
            return True
