# Roach Tide live candle context — research only
This is a separate, direction-only research stream. Neither Whale's main runner nor the frozen Roach paired-exit study is modified. No orders, account keys, position changes, live execution, automatic promotion or profitability claims.

## Course rules implemented
- Use the last completed UTC 1D candle for direction. Confirm a daily swing high only when its high is strictly above **both** closed neighbors; analogous for swing lows. Confirmation time is the right neighbor's close. Ties do not confirm.
- Both latest confirmed highs and lows rising = rising Tide; both falling = falling Tide; otherwise unclear/stay out. A daily close through the most recent opposing swing invalidates the direction; wick alone does not. Equality is conservatively unclear and a broken structure stays invalid until a newly confirmed swing changes the structure (explicit implementation assumptions, not additional course rules).
- Use 4H zone context / 1H timing context, no new entry or timing rule inferred. Lower timeframe candle colors do not have to match the daily direction.
- Fixed rolling warm-up: 90 completed UTC daily candles, 48 completed UTC hourly candles; require all expected bars. Verify native last daily equals aggregation of its 24 hourly bars. Derive 4H and 1H from that same spot feed. Insufficient history, gaps, stale data, malformed OHLC, duplicates, or mismatched daily aggregation fail closed. No cross-venue/spot-perpetual substitution.

## Live read-only feed
BTCUSDT, ETHUSDT, SOLUSDT from Binance Spot public market-data endpoint https://data-api.binance.vision/api/v3/klines (free, no API key). Binance documentation: https://developers.binance.com/en/docs/products/spot/rest-api .
Run `python roach_tide_feed.py --output tide-latest.json` to fetch/check and write an isolated snapshot. A nonzero (2) exit indicates unavailable symbols; output is still explicit stay-out for failed symbols. No order subsystem imported; separate latest data snapshot only. `--input captured.json` allows replay from exact authoritative kline arrays without network.
Command: `python -m unittest -v test_roach_tide_feed.py`. Synthetic unit checks plus a real-feed smoke confirm mechanics, never a trading edge.
The independent research feed does not generate positions. A later pre-registered paper experiment can join prospective independent 4-hour candidate signals at their decision times to this filter and compare net expectancy, missed winners, risk, fees and drawdown. Do not tune using earlier viewed data, add leverage, or change the frozen matched-close study. Stop if data is stale or status unavailable.
