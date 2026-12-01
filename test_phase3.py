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
