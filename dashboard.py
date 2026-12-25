import json
import os
import urllib.request

import pandas as pd
import streamlit as st
from etf_flows import show_etf_flows
from dollar_context import show_dollar_context
from global_market import Asset
from historical_data import Cache
from market_feeds import fetch_asset
from opportunity_scanner import scan_universe
from public_intelligence import discover_sec, facts, annual_facts, filings, insider, institutional, cot, macro
from dashboard_store import watchlist, read_table
from live_store import Store
from risk_manager import position_plan
from portfolio import ranked_walk_forward

st.set_page_config(page_title='Whale Token Bot Global', layout='wide')
st.title('Whale Token Bot Global')
st.caption('Research and simulated trading only | No real order execution')
root = os.getenv('WHALE_DATA_DIR', '.')
os.makedirs(root, exist_ok=True)


def path(name):
    return os.path.join(root, name)


@st.cache_data(ttl=900, show_spinner=False)
def bars(a, source):
    return fetch_asset(a, source, Cache(path('market.db')))


@st.cache_data(ttl=120, show_spinner=False)
def research_data(name, branch="research-data"):
    base = os.getenv(
        'WHALE_RESEARCH_DATA_BASE' if branch == 'research-data' else 'ROACH_RESEARCH_DATA_BASE',
        f'https://raw.githubusercontent.com/korndog1973/whale-token-bot/{branch}',
    ).rstrip('/')
    request = urllib.request.Request(
        f'{base}/{name}',
        headers={'User-Agent': 'WhaleTokenBotDashboard/1.0'},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode('utf-8'))


def show(fn):
    try:
        st.dataframe(fn(), use_container_width=True)
    except Exception as exc:
        st.error('Data unavailable: ' + type(exc).__name__)


page = st.sidebar.radio('Command center', [
    'Markets & watchlist', 'Opportunity scanner', 'TradingView alerts',
    'Whale tracker', 'Fundamentals & institutions', 'Macro & commodities',
    'Paper portfolio', 'Backtest laboratory'
])
if page == 'Markets & watchlist':
    show_dollar_context()
    show_etf_flows()
    with st.form('watch'):
        symbol = st.text_input('Symbol', 'AAPL')
        venue = st.text_input('Venue', 'NASDAQ')
        kind = st.selectbox('Asset class', ['equity', 'crypto', 'commodity_spot', 'etf', 'index'])
        currency = st.text_input('Currency', 'USD')
        provider = st.text_input('Provider symbol', 'aapl.us')
        source = st.selectbox('Source', ['stooq', 'kraken', 'geckoterminal'])
        if st.form_submit_button('Save watchlist asset'):
            watchlist(path('dashboard.db'), add=(Asset(symbol, venue, kind, currency, provider), source))
    items = watchlist(path('dashboard.db'))
    if items:
        i = st.selectbox('Asset', range(len(items)), format_func=lambda i: items[i][0].key)
        a, source = items[i]
        if st.button('Remove asset'):
            watchlist(path('dashboard.db'), remove=(a.symbol, a.venue, a.kind, a.currency))
            st.rerun()
        if st.button('Fetch daily bars'):
            try:
                d = bars(a, source)
                st.line_chart(d.set_index(pd.to_datetime(d.timestamp, unit='s', utc=True)).close)
                st.dataframe(d.tail(20))
            except Exception as exc:
                st.error('Feed unavailable: ' + type(exc).__name__)
elif page == 'Opportunity scanner':
    st.caption('Technical candidate count only; no calibrated probability or trade authorization.')
    if st.button('Scan watchlist'):
        st.dataframe(scan_universe(watchlist(path('dashboard.db')), Cache(path('market.db'))))
elif page in ('TradingView alerts', 'Whale tracker'):
    table = 'tv_alerts' if page == 'TradingView alerts' else 'events'
    d = read_table(path('tv.db' if table == 'tv_alerts' else 'live.db'), table)
    if d.empty:
        st.info('No recorded events. Start the external receiver or collector first.')
    else:
        st.dataframe(d)
        if table == 'events':
            st.bar_chart(d.groupby('side').usd.sum())
    if page == 'Whale tracker':
        st.subheader('Binance Spot whale activity')
        st.caption('Research only. Latest 500 aggregate trades per pair; visible walls may be canceled. Not wallet identification.')
        try:
            whale = research_data('latest.json').get('binance_whales')
            if not whale:
                st.info('Waiting for the next scheduled Binance snapshot.')
            else:
                st.caption('Snapshot UTC: ' + str(whale.get('generated_at', 'unknown')))
                for asset in whale.get('assets', []):
                    with st.expander(asset['symbol'], expanded=True):
                        if asset.get('error'):
                            st.warning('Binance feed unavailable: ' + asset['error'])
                            continue
                        a, b, c = st.columns(3)
                        a.metric('Large buys (USDT)', f"{asset['large_buy_notional_usdt']:,.2f}")
                        b.metric('Large sells (USDT)', f"{asset['large_sell_notional_usdt']:,.2f}")
                        c.metric('Net flow (USDT)', f"{asset['large_trade_net_usdt']:,.2f}")
                        st.caption(f"Threshold: {asset['whale_threshold_usdt']:,.0f} USDT | Large trades: {asset['large_trade_count']}")
                        for label, key in [('Bid walls', 'largest_bid_walls'), ('Ask walls', 'largest_ask_walls'), ('Largest trades', 'largest_trades')]:
                            st.write(label)
                            st.dataframe(pd.DataFrame(asset.get(key, [])), hide_index=True)
        except Exception as exc:
            st.warning('Binance snapshot unavailable: ' + type(exc).__name__)
elif page == 'Fundamentals & institutions':
    company = st.text_input('SEC CIK', '320193')
    symbol = st.text_input('Ticker', 'AAPL')
    if st.button('Discover SEC tickers'):
        show(discover_sec)
    if st.button('Annual financial facts'):
        show(lambda: pd.DataFrame(annual_facts(facts(company), pd.Timestamp.now(tz='UTC').date().isoformat())).T)
    if st.button('Recent SEC filings'):
        show(lambda: filings(company))
    if st.button('Insider transactions'):
        show(lambda: pd.json_normalize(insider(symbol)))
    if st.button('Institutional holdings'):
        show(lambda: pd.json_normalize(institutional(symbol)))
elif page == 'Macro & commodities':
    country = st.text_input('Country code', 'USA')
    indicator = st.text_input('World Bank indicator', 'FP.CPI.TOTL.ZG')
    if st.button('Fetch macro series'):
        show(lambda: macro(country, indicator))
    if st.button('Fetch CFTC positioning'):
        show(cot)
elif page == 'Paper portfolio':
    st.caption('Paper simulation only. No live exchange orders are sent.')
    try:
        ledger = research_data('paper-ledger.json')
        snapshot = research_data('latest.json')
    except Exception as exc:
        st.error('Could not load the persistent paper ledger: ' + type(exc).__name__)
        st.caption('The dashboard reads the scheduled GitHub Actions ledger. It refreshes every two minutes.')
    else:
        if snapshot.get('cross_asset'):
            from cross_asset import summary
            monitor = snapshot['cross_asset']
            st.subheader('Cross-asset risk')
            st.write(summary(monitor))
            st.caption('Signal-time limits for both directions. Existing commitments keep their original terms.')
            with st.expander('Indicator readings and admissions'):
                st.write(monitor['groups'])
                st.dataframe(pd.DataFrame(monitor['indicators']), hide_index=True)
                st.write(ledger.get('last_admissions', {}))
        trades = ledger.get('trades', [])
        active = [t for t in trades if t.get('status') in ('open', 'pending')]
        open_count = sum(t.get('status') == 'open' for t in active)
        pending_count = sum(t.get('status') == 'pending' for t in active)
        metrics = ledger.get('metrics', {})
        c1, c2, c3, c4 = st.columns(4)
        c1.metric('Paper cash', f"${ledger.get('cash', 0):,.2f}")
        c2.metric('Net P&L', f"${metrics.get('net_profit', 0):,.2f}")
        c3.metric('Open / pending', f'{open_count} / {pending_count}')
        c4.metric('Closed trades', str(metrics.get('closed', 0)))
        st.caption(f"Last market scan: {snapshot.get('generated_at', 'unknown')} · $10,000 virtual starting balance")
        if active:
            columns = ['asset', 'side', 'score', 'appetite_score', 'risk_fraction', 'status', 'entry', 'stop', 'targets', 'remaining', 'net']
            rows = [{key: trade.get(key) for key in columns} for trade in active]
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.info('No open or pending paper positions in the latest ledger.')
        st.subheader('Roach Bot | paper research challenger')
        try:
            roach = research_data('roach-ledger.json', 'roach-research-data')
        except Exception:
            roach = {}
        report = roach.get('report')
        if report:
            st.caption(f"Forward study since {roach['started']} · {report['matched_closed']} matched closed trades · {report['active']} active · {report['verdict']}")
            table = [{'Paper scenario': name, **values}
                     for name, values in report['arms'].items()]
            st.dataframe(pd.DataFrame(table), use_container_width=True, hide_index=True)
            st.caption('Same baseline fills and fixed signal-time quantities; not an independent compounded account. Half-equity exposure is a gap-risk sensitivity, not an earnings calendar. Insider filter inactive pending verified data. No real-money trades.')
        else:
            st.info('Awaiting the first scheduled Roach Bot paper research snapshot.')
        with st.expander('Recent simulated trade events'):
            events = pd.DataFrame(ledger.get('events', []))
            if events.empty:
                st.info('No simulated entries or exits have been recorded yet.')
            else:
                st.dataframe(events.tail(25), use_container_width=True, hide_index=True)
elif page == 'Backtest laboratory':
    items = watchlist(path('dashboard.db'))
    if items:
        i = st.selectbox('Asset', range(len(items)), format_func=lambda i: items[i][0].key)
        train = st.number_input('Training bars', min_value=200, value=500)
        test = st.number_input('Test bars', min_value=20, value=100)
        research = st.checkbox('Allow price-only research without historical security gates')
        if st.button('Run walk-forward'):
            try:
                a, source = items[i]
                if a.kind == 'index':
                    raise ValueError('Index not directly tradable')
                d = bars(a, source)
                folds = ranked_walk_forward(
                    d, train=int(train), test=int(test),
                    periods=365 if a.kind == 'crypto' else 252,
                    require_gates=not research
                )
                st.write('Folds:', len(folds))
                for fold in folds:
                    st.write('Held-out interval', fold['start'], fold['end'], 'Selected:', fold['selected'])
                    if fold['held_out']:
                        h = fold['held_out']
                        st.json({k: v for k, v in h.items() if k != 'equity'})
                        st.line_chart(h['equity'])
            except Exception as exc:
                st.error('Backtest unavailable: ' + type(exc).__name__)
    else:
        st.info('Add a watchlist asset first.')
