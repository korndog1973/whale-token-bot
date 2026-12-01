"""Daily scoring, completed-week confirmation, and historical research."""
import math

import pandas as pd

from strategy_library import features

WEIGHTS = {"trend": 25, "momentum": 20, "reversal": 25, "weekly": 20, "risk": 10}
DAY = 86400


def evidence(candles, continuous=False):
    daily = features(candles.reset_index(drop=True))
    close = daily.close
    histogram = daily.macd - daily.macd_signal
    atr_pct = 100 * daily.atr / close
    support = daily.low.shift(2).rolling(20).min()
    sweep = daily.low.shift().lt(support) & close.shift().gt(support)
    breakout = close.gt(daily.high.shift())
    oversold_recovery = daily.rsi.shift().lt(30) & daily.rsi.ge(30)
    divergence = daily.rsi_bull_div.shift().eq(True)
    weekly = pd.Series(float("nan"), index=daily.index)
    if continuous:
        dates = pd.to_datetime(daily.timestamp, unit="s", utc=True)
        weeks = dates.dt.normalize() - pd.to_timedelta(dates.dt.weekday, unit="D")
        grouped = daily.assign(week=weeks, date=dates.dt.normalize()).groupby("week")
        completed = grouped.close.last()[grouped.date.nunique().eq(7)]
        completed = completed.asfreq("7D")
        average = completed.rolling(10).mean()
        alignment = completed.gt(average).where(average.notna()).astype(float)
        if not alignment.empty:
            week_end = dates.dt.normalize() + pd.Timedelta(days=1)
            week_end -= pd.to_timedelta(week_end.dt.weekday, unit="D")
            weekly = week_end.map(alignment.set_axis(alignment.index + pd.Timedelta(days=7)))
    parts = pd.DataFrame({
        "trend": 15 * close.gt(daily.sma50) + 10 * daily.sma50.gt(daily.sma200),
        "momentum": 10 * daily.rsi.between(50, 70) + 10 * histogram.gt(0),
        "reversal": 10 * (sweep & breakout) + 10 * (divergence & breakout) + 5 * oversold_recovery,
        "weekly": 20 * weekly.fillna(0),
        "risk": 10 * (atr_pct.gt(0) & atr_pct.le(4)),
    })
    return daily, parts, weekly, atr_pct, {
        "support_sweep_confirmed": sweep & breakout,
        "rsi_divergence_confirmed": divergence & breakout,
        "rsi_oversold_recovery": oversold_recovery,
    }


def assess(candles, continuous=False, executable_proxy=True):
    daily, parts, weekly, atr_pct, reversal = evidence(candles, continuous)
    components = {name: int(parts[name].iloc[-1]) for name in WEIGHTS}
    volatility = float(atr_pct.iloc[-1])
    close = daily.close.iloc[-1]
    drawdown = 100 * (1 - close / daily.close.tail(60).max())
    return {
        "ranking_score": sum(components.values()),
        "score_components": {name: {"earned": points, "maximum": WEIGHTS[name]}
                             for name, points in components.items()},
        "reversal": {name: bool(values.iloc[-1]) for name, values in reversal.items()},
        "weekly_confirmation": None if pd.isna(weekly.iloc[-1]) else bool(weekly.iloc[-1]),
        "risk": {"atr_pct": volatility if math.isfinite(volatility) else None,
                 "drawdown_60_bar_pct": float(drawdown),
                 "elevated_volatility": volatility > 4 if math.isfinite(volatility) else None},
        "historical_validation": validate(daily, parts) if executable_proxy else None,
    }


def validate(daily, parts, threshold=60, hold=5, cost=0.005):
    """Fixed rules evaluated on the final chronological third after warm-up."""
    boundary = max(200, len(daily) * 2 // 3)
    scores = parts.sum(axis=1)
    outcomes = []
    signal = boundary
    while signal + hold + 1 < len(daily):
        if scores.iloc[signal] < threshold:
            signal += 1
            continue
        entry = daily.open.iloc[signal + 1]
        exit_price = daily.open.iloc[signal + hold + 1]
        gross = exit_price / entry
        outcomes.append(float(gross * (1 - cost) / (1 + cost) - 1))
        signal += hold
    return {"status": "insufficient_history" if boundary + hold + 1 >= len(daily)
            else "evaluated", "holdout_start_index": boundary, "holdout_bars": len(daily) - boundary,
            "threshold": threshold, "holding_bars": hold, "cost_per_side": cost,
            "trades": len(outcomes), "net_return": math.prod(1 + value for value in outcomes) - 1
            if outcomes else None, "win_rate": sum(value > 0 for value in outcomes) / len(outcomes)
            if outcomes else None}
