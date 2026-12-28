# Whale/Roach systematic research, December 28 2026
## Objective
Improve net expectancy and drawdown, not trade frequency. Preserve existing paper engines as baselines. No leverage, exchange orders, paid services or recommendations.

## What established systematic managers and engines teach
* AQR [century of trend evidence](https://www.aqr.com/insights/research/journal-article/a-century-of-evidence-on-trend-following-investing) and [which trend is your friend](https://www.aqr.com/insights/research/journal-article/which-trend-is-your-friend): simple trend variants, diversified markets, execution/sizing and trading cost matter more than piling on indicators.
* Man AHL [speed tradeoff](https://www.man.com/insights/need-for-speed-trend-following) and [crypto trend](https://www.man.com/insights/in-crypto-we-trend): faster signals can protect faster yet incur turnover; scale volatility, treat correlated crypto as one cluster.
* Winton [trend following](https://www.winton.com/news/what-is-trend-following): diversify and scale by risk. These are documented practices, not their proprietary models.
* AQR [actual institutional trading costs](https://www.aqr.com/insights/research/working-paper/trading-costs-of-asset-pricing-anomalies): cost can erase short-horizon edges. Implement fee stress before judging results.
* Bailey et al. [backtest overfitting](https://ssrn.com/abstract=2326253): selection across many tested variations inflates performance. Freeze only three arms and count all trials.
* Open-source LEAN [reality modeling](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/key-concepts), Freqtrade [lookahead checks](https://www.freqtrade.io/en/stable/lookahead-analysis/) and [protections](https://www.freqtrade.io/en/stable/plugins/), Hummingbot [time-limit executor](https://hummingbot.org/strategies/v2-strategies/executors/positionexecutor/): separate costs/latency, prefix invariance, cooldowns and time stops. Public software does not prove bot users profit. No audited public "best bot" found.
* Jordi Visser [Cross-Asset Risk Monitor](https://www.youtube.com/watch?v=6SF7CHQ9Qrk) is already represented by independent seven-pillar proxy and paired BTC-long paper gate (draft PR #12), not exact proprietary CARM. Add its dated context to execution audit only.

## Reproducible first research run
Three fixed, no-short, no-leverage arms: capped risk-scaled hold, 60-session trend, 20/60/120-session equal-vote ensemble. All use 20% max allocation per asset and 8% annualized individual volatility budget, rebalance at first weekly open from prior completed closes. This is a cluster cap of 60% target gross, actual holdings can drift between rebalances; not an independently measured portfolio risk limit. Start/final liquidation modeled; incremental costs 20 and 40 bps per side, no cash yield. Fee assumptions include spread/slippage proxy; real fills, gap/intraday drawdown, taxes, funding, borrow etc not guaranteed. Only daily-open DD measured. No tuning to recent period.

Sources: public Binance Spot BTCUSDT/ETHUSDT/SOLUSDT, 2,187 aligned daily bars per asset Jan 1 2021–Dec 27 2026; Yahoo Finance daily chart SPY/IEF/GLD, 1,502 aligned sessions Jan 4 2021–Dec 24 2026, OHLC scaled by adjusted close to close (total-return proxy; not executable raw prices). Equity holidays only alignment and weekday/gap checked, full independent exchange calendar not yet verified. Separate portfolios; no cross-portfolio optimization. Data only retained privately. 2022–24 earlier period and 2025/26 later retrospective windows with predeclared rule choices; not truly unseen prospective validation.

The public repository intentionally contains no market data, analysis result payloads, private paper ledger or account records. Use local permitted input and keep outputs private. Following the initial retrospective tests, no candidate has been promoted.

## Promotion criteria
Require net positive expectancy under doubled cost assumptions, out-of-sample and prospective comparison, at least 50 matched closed outcomes as a review milestone (not proof), and robust drawdown/return through different regimes. No automatic promotion, live trades or leverage.
