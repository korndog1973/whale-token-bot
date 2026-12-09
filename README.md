# Whale Token Bot

Read-only monitoring and market research. No real-money execution.

## Phase 3 market scan

Run `python community_scan.py` after installing `requirements.txt`. The report contains 25 explicitly mapped assets. It preserves the daily indicators and includes each feed failure.

| Component | Points | Rules |
| --- | ---: | --- |
| Trend | 25 | 15 for close above SMA50, 10 for SMA50 above SMA200 |
| Momentum | 20 | 10 for RSI 50–70, 10 for positive MACD histogram |
| Reversal | 25 | 10 each for prior support sweep or confirmed bullish RSI divergence followed by a close above the prior high, 5 for RSI crossing up through 30 |
| Weekly | 20 | Most recently completed UTC week closes above its 10-week mean |
| Risk | 10 | Daily ATR is positive and at most 4% of close |

Weekly scoring uses complete seven-day crypto weeks with ten consecutive observations. Missing weekly data gets zero points and a null confirmation, so unsupported instruments have an effective ceiling of 80. Scores are descriptive heuristics. ATR and 60-bar drawdown describe price risk. Spreads and liquidity are unmeasured.

The fixed-rule holdout uses the last chronological third after at least 200 warm-up bars. A score of at least 60 at the close enters at the next open, holds five bars, then exits at the open with 0.5% cost per side. Positions do not overlap. Results omit dividends, liquidity and execution effects, and use the current universe, which can introduce survivorship bias. The simulation covers equities, ETFs and crypto. Zero trades have null return and win rate.

Spot XAU/USD is price-only. The scan tries explicit spot symbols and surfaces failures without substituting a futures contract or ETF. Public feeds can be delayed or unavailable.

Never commit credentials. Use environment variables.


## Binance public whale-flow research

Run `python binance_whales.py` to write `binance-whales.json`. This is an
**optional read-only** Binance Spot snapshot for BTCUSDT, ETHUSDT, and SOLUSDT,
with the existing $10,000 notional threshold. It reports recent large
aggressive buys/sells from Binance aggregate trades and visible bid/ask
liquidity walls from the public order book. Network errors are reported
per symbol. It requires no Binance credentials and **never places orders**.

Important limitations: the latest 500 aggregate trades are not a fixed
time window, order-book depth is only a snapshot, and neither source can
prove a trader's identity or measure on-chain wallet transfers. Binance
USDT-quoted notional is not guaranteed to equal USD. These observations
are kept separate from the bot's existing daily scoring and paper ledger.
The script must be invoked separately or added to the scan schedule to
refresh the JSON file; dashboard publishing is not yet wired.
