# Top-down candle context (paper research only)

Day 1: the **closed** candle's close versus open determines green, red or neutral; high/low are recorded but do not determine color. Upper wick = high minus max(open, close); lower wick = min(open, close) minus low; body = absolute close minus open; range = high minus low. Day 2: 24 hourly bars make one UTC day and six four-hour bars. Assess the completed daily candle first, then the latest completed 4H and 1H candles. A green day can include red 4H bars.

Run:
`python topdown_candle_research.py candles.csv --venue "explicit exchange and market type" --symbol BTC/USDT --as-of 2026-12-13T06:00:00Z --candidate long`

CSV columns: timestamp (ISO opening time with timezone), open, high, low, close. Input must be 24/7 crypto OHLC from a single explicitly identified instrument/feed; do not mix spot and perpetuals. No market data is downloaded or substituted; not for equities with market sessions. Missing latest completed bars cause unavailable output, not stale fallback. All future/in-progress candles are ignored. Without candidate, output is context only. The candidate is an existing hypothetical paper signal, not an output signal.

Whale: compare this context against existing daily/weekly signals, not a new primary rule. Roach: compare against independently generated 4H paper signals; do not change the frozen matched study. Color alignment is an exploratory label, not a tested trend filter or performance claim. Before any promotion, compare accepted/skipped signals on unseen, time-ordered data net of modeled fees/slippage, drawdown, trade count, and missed winners. No settings, broker, credentials, ledgers, scheduler, production dashboard or alerts changed. No order execution.

Run tests: `python -m unittest -v test_topdown_candle_research.py`. Synthetic fixtures, no claim of profitability.
