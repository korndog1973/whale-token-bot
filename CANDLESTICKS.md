# Candlestick research engine

Use chronological, closed, positive OHLC candles for one asset and timeframe at a time. The detector provides 30 named rule-based formations. Classic uses full-range gaps; crypto uses body gaps with a 10% previous-range tolerance. These are explicit experimental definitions, not a certified reproduction of Nison or Bulkowski. Some patterns overlap, including abandoned babies and doji stars. Trend context uses a five-bar price change. Support/resistance use prior rolling extremes and trendline confirmation is a prior-close regression slope.

Example:
    from candlestick_patterns import detect
    from pattern_backtester import events, statistics, walk_forward
    print(statistics(events(candles, mode='classic')))
    print(walk_forward(candles, mode='crypto'))

Run pytest -q. Test modes separately. Neutral patterns are detected but not assigned directional trades. Entry is next open; exit is close after hold bars. Bearish returns are hypothetical directional research, not executable short trades. Fees and slippage are estimated on both sides. Overlapping events are not a portfolio; no portfolio drawdown or Sharpe is reported. Wilson intervals are descriptive and assume independent observations, which overlapping signals violate. Walk-forward selects positive mean training patterns with at least 30 samples, excludes trades crossing fold boundaries, and reports held-out results. No real market dataset has been validated. No historical stock win rates are hardcoded.

The new combined score accepts external boolean confirmations, reports coverage, and blocks unknown or failed security. It is separate from the legacy score and is not yet wired to live alerts. No order execution exists.
