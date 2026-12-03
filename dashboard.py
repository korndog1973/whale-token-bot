import os
import pandas as pd
import streamlit as st
from etf_flows import show_etf_flows
from dollar_context import show_dollar_context
from global_market import Asset
from historical_data import Cache
from market_feeds import fetch_asset
from opportunity_scanner import scan_universe
from public_intelligence import discover_sec,facts,annual_facts,filings,insider,institutional,cot,macro
from dashboard_store import watchlist,read_table
from live_store import Store
from risk_manager import position_plan
from portfolio import ranked_walk_forward

st.set_page_config(page_title='Whale Token Bot Global',layout='wide')
st.title('Whale Token Bot Global')
st.caption('Research and simulated trading only | No real order execution')
root=os.getenv('WHALE_DATA_DIR','.')
os.makedirs(root,exist_ok=True)
def path(name): return os.path.join(root,name)
@st.cache_data(ttl=900,show_spinner=False)
def bars(a,source):
    return fetch_asset(a,source,Cache(path('market.db')))
def show(fn):
    try: st.dataframe(fn(),use_container_width=True)
    except Exception as exc: st.error('Data unavailable: '+type(exc).__name__)

page=st.sidebar.radio('Command center',['Markets & watchlist','Opportunity scanner','TradingView alerts','Whale tracker','Fundamentals & institutions','Macro & commodities','Paper portfolio','Backtest laboratory'])
if page=='Markets & watchlist':
    show_dollar_context()
    show_etf_flows()
    with st.form('watch'):
        symbol=st.text_input('Symbol','AAPL'); venue=st.text_input('Venue','NASDAQ')
        kind=st.selectbox('Asset class',['equity','crypto','commodity_spot','etf','index'])
        currency=st.text_input('Currency','USD'); provider=st.text_input('Provider symbol','aapl.us')
        source=st.selectbox('Source',['stooq','kraken','geckoterminal'])
        if st.form_submit_button('Save watchlist asset'):
            watchlist(path('dashboard.db'),add=(Asset(symbol,venue,kind,currency,provider),source))
    items=watchlist(path('dashboard.db'))
    if items:
        i=st.selectbox('Asset',range(len(items)),format_func=lambda i:items[i][0].key)
        a,source=items[i]
        if st.button('Remove asset'):
            watchlist(path('dashboard.db'),remove=(a.symbol,a.venue,a.kind,a.currency)); st.rerun()
        if st.button('Fetch daily bars'):
            try:
                d=bars(a,source); st.line_chart(d.set_index(pd.to_datetime(d.timestamp,unit='s',utc=True)).close); st.dataframe(d.tail(20))
            except Exception as exc: st.error('Feed unavailable: '+type(exc).__name__)
elif page=='Opportunity scanner':
    st.caption('Technical candidate count only; no calibrated probability or trade authorization.')
    if st.button('Scan watchlist'):
        st.dataframe(scan_universe(watchlist(path('dashboard.db')),Cache(path('market.db'))))
elif page in ('TradingView alerts','Whale tracker'):
    table='tv_alerts' if page=='TradingView alerts' else 'events'
    d=read_table(path('tv.db' if table=='tv_alerts' else 'live.db'),table)
    if d.empty: st.info('No recorded events. Start the external receiver or collector first.')
    else:
        st.dataframe(d)
        if table=='events': st.bar_chart(d.groupby('side').usd.sum())
elif page=='Fundamentals & institutions':
    company=st.text_input('SEC CIK','320193'); symbol=st.text_input('Ticker','AAPL')
    if st.button('Discover SEC tickers'): show(discover_sec)
    if st.button('Annual financial facts'):
        show(lambda:pd.DataFrame(annual_facts(facts(company),pd.Timestamp.now(tz='UTC').date().isoformat())).T)
    if st.button('Recent SEC filings'): show(lambda:filings(company))
    if st.button('Insider transactions'): show(lambda:pd.json_normalize(insider(symbol)))
    if st.button('Institutional holdings'): show(lambda:pd.json_normalize(institutional(symbol)))
elif page=='Macro & commodities':
    country=st.text_input('Country code','USA'); indicator=st.text_input('World Bank indicator','FP.CPI.TOTL.ZG')
    if st.button('Fetch macro series'): show(lambda:macro(country,indicator))
    if st.button('Fetch CFTC positioning'): show(cot)
elif page=='Paper portfolio':
    store=Store(path('live.db'))
    st.caption('Existing simulated positions only. No manual entry without verified gates.')
    st.dataframe(read_table(path('live.db'),'account'))
    d=read_table(path('live.db'),'paper'); st.dataframe(d)
    if not d.empty:
        closed=d[d.status=='closed'].copy()
        if not closed.empty:
            closed['net_pnl']=closed.units*(closed.exit*.998*.997-closed.entry*1.002*1.003)
            st.metric('Recorded closed P&L',f"{closed.net_pnl.sum():,.2f}")
            st.caption('Closed-trade P&L only, not a historical equity curve.')
elif page=='Backtest laboratory':
    items=watchlist(path('dashboard.db'))
    if items:
        i=st.selectbox('Asset',range(len(items)),format_func=lambda i:items[i][0].key)
        train=st.number_input('Training bars',min_value=200,value=500)
        test=st.number_input('Test bars',min_value=20,value=100)
        research=st.checkbox('Allow price-only research without historical security gates')
        if st.button('Run walk-forward'):
            try:
                a,source=items[i]
                if a.kind=='index': raise ValueError('Index not directly tradable')
                d=bars(a,source)
                folds=ranked_walk_forward(d,train=int(train),test=int(test),periods=365 if a.kind=='crypto' else 252,require_gates=not research)
                st.write('Folds:',len(folds))
                for f in folds:
                    st.write('Held-out interval',f['start'],f['end'],'Selected:',f['selected'])
                    if f['held_out']:
                        h=f['held_out']; st.json({k:v for k,v in h.items() if k!='equity'}); st.line_chart(h['equity'])
            except Exception as exc: st.error('Backtest unavailable: '+type(exc).__name__)
    else: st.info('Add a watchlist asset first.')
