# Local research setup

Python 3.11 recommended.

    python -m venv .venv
    pip install -r requirements.txt
    pytest -q
    python bot.py candles.csv

Activate the virtual environment before installing dependencies. CSV input must contain chronological closed candles with open, high, low, close, volume columns. Use daily candles for SMA200. Run separately for each timeframe. Export environment variables in your shell; .env.example is a template and is not automatically loaded.

The Solana function retrieves signatures for a supplied address only. It does not classify swaps or value them in USD. Telegram is a callable helper, not an automatic alert loop. Research scoring is partial (maximum 75), Elliott detection is experimental, and backtesting is a simple long-only simulation. No live paper trading service is deployed. No real order execution exists.

Pending: live OHLCV and swap provider, deduplication, wallet attribution, security gates, exchange flows, derivatives metrics, volume profile, session VWAP, divergence, full Elliott counts, multi-timeframe orchestration, persistent paper portfolio, full performance metrics and deployment.
