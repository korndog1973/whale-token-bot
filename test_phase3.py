import numpy as np
import pandas as pd

from phase3 import WEIGHTS, assess, evidence, validate


def candles(count=310):
    bars = np.arange(count)
    close = 100 + bars / 4 + 5 * np.sin(bars / 6)
    return pd.DataFrame({"timestamp": 4 * 86400 + bars * 86400,
                         "open": close, "high": close + 1, "low": close - 1,
                         "close": close, "volume": 100})


def test_live_components_and_prefix_invariance():
    data = candles()
    _, full, weekly, _, _ = evidence(data, continuous=True)
    assert weekly.notna().any()
    for end in (201, 237, 300):
        _, prefix, _, _, _ = evidence(data.iloc[:end], continuous=True)
        pd.testing.assert_frame_equal(prefix, full.iloc[:end])
    report = assess(data)
    assert report["weekly_confirmation"] is None
    assert sum(WEIGHTS.values()) == 100
    assert report["ranking_score"] == sum(item["earned"] for item in report["score_components"].values())
    assert all(0 <= item["earned"] <= item["maximum"] for item in report["score_components"].values())


def test_holdout_executes_only_at_future_opens_with_costs():
    data = candles(215)
    data["open"] = 100.0
    scores = pd.DataFrame({"trend": np.zeros(len(data))})
    scores.loc[[199, 200, 201, 214], "trend"] = 100
    data.loc[206, "open"] = 110
    result = validate(data, scores)
    assert result["trades"] == 1
    assert abs(result["net_return"] - (1.1 * .995 / 1.005 - 1)) < 1e-12


def test_spot_quote_is_reported_without_counting_as_daily_coverage(monkeypatch):
    import opportunity_scanner
    from community_scan import snapshot
    from global_market import Asset
    from market_feeds import FeedUnavailable

    now = pd.Timestamp("2026-11-30T20:00:00Z")

    class QuoteResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"symbol": "XAU", "price": 4100, "updatedAt": "2026-11-30T19:59:00Z"}

    def unavailable(*args):
        raise FeedUnavailable([])

    monkeypatch.setattr(opportunity_scanner, "fetch_with_fallback", unavailable)
    monkeypatch.setattr(opportunity_scanner.requests, "get", lambda *args, **kwargs: QuoteResponse())
    gold = Asset("XAUUSD", "spot", "commodity_spot", "USD", "xauusd")
    report = snapshot(lambda _: opportunity_scanner.scan_universe([(gold, "stooq")], now=now))
    row = report["results"][0]
    assert report["successful_assets"] == 0
    assert row["analysis_scope"] == "quote_only"
    assert row["ranking_score"] is None
    assert row["spot_quote"]["age_seconds"] == 60
