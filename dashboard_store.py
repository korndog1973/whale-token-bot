"""Local dashboard state; no brokerage connectivity."""
import sqlite3
from pathlib import Path
import pandas as pd
from global_market import Asset

def watchlist(path='dashboard.db',add=None,remove=None):
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE IF NOT EXISTS watchlist(symbol TEXT,venue TEXT,kind TEXT,currency TEXT,provider_symbol TEXT,source TEXT,PRIMARY KEY(symbol,venue,kind,currency))')
        if add:
            a,source=add
            db.execute('INSERT OR REPLACE INTO watchlist VALUES(?,?,?,?,?,?)',(a.symbol,a.venue,a.kind,a.currency,a.provider_symbol,source))
        if remove:
            db.execute('DELETE FROM watchlist WHERE symbol=? AND venue=? AND kind=? AND currency=?',remove)
        return [(Asset(*row[:5]),row[5]) for row in db.execute('SELECT * FROM watchlist ORDER BY kind,symbol')]

def read_table(path,table):
    if table not in ('events','paper','account','tv_alerts'): raise ValueError('Unknown table')
    if not Path(path).is_file(): return pd.DataFrame()
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True) as db:
        if not db.execute('SELECT 1 FROM sqlite_master WHERE type="table" AND name=?',(table,)).fetchone(): return pd.DataFrame()
        return pd.read_sql_query(f'SELECT * FROM {table} LIMIT 10000',db)
