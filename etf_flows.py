"""US spot crypto ETF net flows from CryptoETF's public chart widget."""
from urllib.parse import urlencode

import streamlit as st
from streamlit.components.v1 import iframe


ASSETS = ('SOL', 'HYPE', 'SUI', 'ZEC', 'BTC', 'ETH', 'XRP', 'LINK', 'HBAR',
          'AVAX', 'DOGE', 'LTC', 'DOT', 'BNB', 'NEAR', 'TRX', 'All assets')
PERIODS = {'1 week': '1w', '1 month': '1m', '3 months': '3m'}


def show_etf_flows():
    st.subheader('US spot crypto ETF flows')
    asset = st.selectbox('ETF underlying', ASSETS)
    period = st.radio('Flow history', PERIODS.keys(), horizontal=True)
    slug = {'HYPE': 'hyp', 'All assets': 'all'}.get(asset, asset.lower())
    query = urlencode({'type': 'flow', 'assets': slug, 'period': PERIODS[period], 'theme': 'auto'})
    chart_url = f'https://cryptoetf.today/embed/widget?{query}'
    iframe(chart_url, height=346, scrolling=True)
    st.caption(f'Crypto ETF flows by [CryptoETF](https://cryptoetf.today/) · [Open chart]({chart_url})')
    st.caption('Daily net flow in US dollars. Recent figures can change as funds report.')
