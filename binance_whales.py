"""Read-only Binance Spot whale-flow snapshot for the existing research bot.

Public endpoint data only. No account access, orders, API keys, or trading.
Order-book depth is a *snapshot* of visible resting liquidity, not a whale
transaction or proof of the identity of a trader.
"""
from datetime import datetime, timezone
import json
import os
import requests

API = "https://api.binance.com"
SYMBOLS = ("BTCUSDT", "ETHUSDT", "SOLUSDT")
THRESHOLD_USD = 10000.0


def _public_get(session, path, params):
    response = session.get(API + path, params=params, timeout=12)
    response.raise_for_status()
    return response.json()


def analyze(symbol, session=requests, threshold_usd=THRESHOLD_USD):
    if symbol not in SYMBOLS:
        raise ValueError("Unsupported Binance spot symbol")
    if threshold_usd <= 0:
        raise ValueError("threshold_usd must be positive")
    book = _public_get(session, "/api/v3/depth", {"symbol": symbol, "limit": 100})
    trades = _public_get(session, "/api/v3/aggTrades", {"symbol": symbol, "limit": 500})

    def levels(side):
        output = []
        for price, quantity in book[side]:
            price, quantity = float(price), float(quantity)
            notional = price * quantity
            if notional >= threshold_usd:
                output.append({"price": price, "quantity": quantity, "notional_usdt": round(notional, 2)})
        return sorted(output, key=lambda x: x["notional_usdt"], reverse=True)[:10]

    large_trades = []
    buy_usdt = sell_usdt = 0.0
    for t in trades:
        notional = float(t["p"]) * float(t["q"])
        if notional < threshold_usd:
            continue
        # Binance "m" = buyer is market maker, so the aggressor sold.
        side = "sell" if t["m"] else "buy"
        if side == "buy":
            buy_usdt += notional
        else:
            sell_usdt += notional
        large_trades.append({
            "side": side, "notional_usdt": round(notional, 2),
            "price": float(t["p"]),
            "time_utc": datetime.fromtimestamp(t["T"] / 1000, timezone.utc).isoformat(),
        })
    return {
        "symbol": symbol, "market": "Binance Spot", "currency": "USDT",
        "whale_threshold_usdt": threshold_usd,
        "large_trade_count": len(large_trades),
        "large_buy_notional_usdt": round(buy_usdt, 2),
        "large_sell_notional_usdt": round(sell_usdt, 2),
        "large_trade_net_usdt": round(buy_usdt - sell_usdt, 2),
        "largest_trades": sorted(large_trades, key=lambda x: x["notional_usdt"], reverse=True)[:10],
        "largest_bid_walls": levels("bids"),
        "largest_ask_walls": levels("asks"),
        "sample_notes": "Last 500 aggregate trades only; not a fixed time window. Order-book walls can be canceled or spoofed.",
    }


def snapshot(symbols=SYMBOLS, session=requests):
    result = {"source": "binance_public_spot", "research_only": True,
              "order_execution": False,
              "generated_at": datetime.now(timezone.utc).isoformat(), "assets": []}
    for symbol in symbols:
        try:
            result["assets"].append(analyze(symbol, session))
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            result["assets"].append({"symbol": symbol, "error": type(exc).__name__})
    return result


if __name__ == "__main__":
    from pathlib import Path
    Path(os.getenv("BINANCE_WHALE_OUTPUT", "binance-whales.json")).write_text(
        json.dumps(snapshot(), indent=2, allow_nan=False) + "\n"
    )
