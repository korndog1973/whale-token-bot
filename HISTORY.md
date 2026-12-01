# Historical market intelligence

Public Kraken OHLC endpoint supports BTC, ETH, SOL (recent ~720 bars). Import older downloaded Kraken OHLCVT CSV via archive; see https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data . GeckoTerminal pool OHLCV requires a Solana pool address and token side, not just ticker; see https://api.geckoterminal.com/docs/index.html . Limits and coverage vary. No provider requests were live-tested here. Kraken volume is base units, pool volume is provider-defined USD volume; do not mix sources. Cache separately by pool and token side. No credentials required for these public endpoints.

Example Python:
    from historical_data import kraken, pool, Cache
    from historical_features import multi_timeframe, historical_context
    from portfolio import ranked_walk_forward
    d = kraken('BTC', 1440)
    Cache().save('kraken','BTC',86400,d)
    print(ranked_walk_forward(d))

Cache is local SQLite, deduplicated by source/asset/interval/timestamp. Missing intervals are not filled. Resampling assumes unique aligned timestamps; only complete groups are retained. Multi-timeframe features are separate frames, not yet joined into a combined signal; use daily candles for SMA200. Portfolio simulation is single asset, long-only, non-leveraged, next-open entry, stop-first, trailing stop updated after close, bearish exits next open. Equity is marked at estimated liquidation value; no forced final liquidation. Sharpe and Sortino assume regularly spaced bars and zero risk-free rate; set periods appropriately. No multi-asset allocation or continuous fold equity yet. Ranking uses training return with minimum completed trades, held-out only for selected strategy.

Historical whale/security/liquidity records must be imported by caller with available_at UTC epoch seconds and boolean whale_buy, whale_sell, security, liquidity columns. Backward join with one-bar freshness; missing records block entry by default. No historical whale provider is implemented. Do not apply present-day security to old candles. Research-only opt-out require_gates=False permits price-only experiments, not live alerts. Fibonacci uses prior 50-bar extrema; Elliott uses existing confirmed candidate detector. Wave2 entry is deliberately disabled pending a real causal Wave2 detector; separate wave3-confirmed research mask is available. No live trading, no private keys. Run pytest -q.
