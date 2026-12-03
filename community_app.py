"""Public-safe, stateless research dashboard. No account secrets or private databases."""
import streamlit as st
from etf_flows import show_etf_flows
from dollar_context import show_dollar_context
import pandas as pd
from community_scan import UNIVERSE
from market_feeds import fetch_with_fallback
from opportunity_scanner import scan_universe
st.set_page_config(page_title='Whale Token Bot Global',layout='wide')
st.title('Whale Token Bot Global')
st.caption('Public research demo | No real orders | No persistent personal data')
@st.cache_data(ttl=3600)
def prices(i):
    a,source=UNIVERSE[i]
    return fetch_with_fallback(a,source)
@st.cache_data(ttl=3600)
def ranking():
    return scan_universe(UNIVERSE)
show_dollar_context()
show_etf_flows()
i=st.selectbox('Market',range(len(UNIVERSE)),format_func=lambda i:UNIVERSE[i][0].key)
if st.button('Load daily chart'):
    try:
        d=prices(i)
        st.caption('Data provider: '+d.attrs.get('provider','unknown'))
        st.line_chart(d.set_index(pd.to_datetime(d.timestamp,unit='s',utc=True)).close)
        st.dataframe(d.tail(20))
    except Exception as exc: st.warning('Provider unavailable: '+type(exc).__name__)
if st.button('Scan markets'):
    st.dataframe(ranking())
st.info('TradingView webhooks, private watchlists and persistent paper accounts are not enabled on this public demo.')
