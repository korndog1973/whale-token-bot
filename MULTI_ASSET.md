# Whale Token Bot Global

Scope: global equities, crypto, commodities, ETFs and indices. Existing Solana modules remain intact. All execution is simulated.

global_market.Asset identifies instrument, venue, asset class, currency and provider symbol. ingest supports public Kraken and GeckoTerminal crypto adapters and generic OHLCV CSV for other markets. CSV requires timestamp (UTC epoch seconds), open, high, low, close, volume. Supply closed, consistently adjusted data and actual session timestamps. Cache separates provider and asset. scan returns research candidates only; it deliberately does not qualify trades without security and liquidity evidence. research wraps the existing single-asset walk-forward engine; futures and nontradable indices are rejected.

Roadmap: add licensed global equity and commodity feeds, exchange calendars, corporate actions, point-in-time universes, FX conversion, futures contract multipliers and rolls, cross-asset allocation, institutional participation and CFTC data, asset-specific risk gates, global dashboard and alerts. Stock block trades and futures positioning are not equivalent to verified crypto whale swaps. Coverage and real-time data depend on provider entitlements. No claim of universal coverage or live deployment. No real orders or private keys.

Run pytest -q. Existing crypto adapters have not been live-tested. CSV import is not an automatic stock or commodity feed. Daily SMA200 needs daily sessions. Existing research defaults are crypto-oriented and require asset-specific validation.
