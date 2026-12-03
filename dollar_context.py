"""Daily US Dollar Index context shared by both dashboards."""
import pandas as pd
import streamlit as st

from global_market import Asset
from market_feeds import fetch_asset


@st.cache_data(ttl=900, show_spinner=False)
def dollar_history():
    asset = Asset('DXY', 'ICE', 'index', 'USD', 'DX-Y.NYB')
    return fetch_asset(asset, 'yahoo')


def show_dollar_context():
    st.subheader('US Dollar Index (DXY)')
    try:
        history = dollar_history()
    except Exception:
        st.info('DXY data is unavailable.')
        return
    if len(history) < 2:
        st.info('Waiting for two completed DXY sessions.')
        return
    dates = pd.to_datetime(history.timestamp, unit='s', utc=True)
    closes = history.set_index(dates).close
    latest = closes.iloc[-1]
    previous = closes.iloc[-2]
    change = (latest / previous - 1) * 100
    st.metric('Dollar index', f'{latest:.2f}', f'{change:+.2f}%', delta_color='off')
    st.caption(f'Latest completed session {dates.iloc[-1]:%Y-%m-%d} · Yahoo Finance')
    if pd.Timestamp.now(tz='UTC').normalize() - dates.iloc[-1] > pd.Timedelta(days=4):
        st.info('Latest reading is stale. Market bias unavailable.')
    else:
        bias = 'Bullish' if latest < previous else 'Bearish' if latest > previous else 'Neutral'
        st.write(f'Inverse-dollar market bias: **{bias}**')
    st.line_chart(closes.tail(90).rename('DXY'))
