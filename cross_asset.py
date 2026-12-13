"""Daily paper-risk overlay. Higher scores mean stronger risk appetite."""
import csv
import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from statistics import mean
from urllib.parse import quote

import requests

# Negative signs invert defensive or tightening indicators.
GROUPS = {
    "Policy": (25, "WALCL -DGS2 -^TNX -^IRX SHY"),
    "Volatility": (20, "-^VIX -^MOVE -^VIX3M -^VVIX"),
    "Credit": (15, "-BAMLH0A0HYM2 -BAMLC0A0CM HYG JNK"),
    "Technology": (15, "QQQ SMH NVDA AMD AVGO"),
    "Crypto": (15, "BTC-USD ETH-USD SOL-USD BTC_FLOW"),
    "Dollar and commodities": (10, "-DX-Y.NYB -GLD HG=F WTI_PROXY SLV"),
}
FRED = {"WALCL", "DGS2", "BAMLH0A0HYM2", "BAMLC0A0CM"}


def limits(score):
    if score is not None and 0 <= score <= 100:
        for threshold, fraction, cap in [(85, .01, 5), (70, .0075, 4),
                                         (50, .005, 3), (30, .0025, 2)]:
            if score >= threshold:
                return fraction, cap
    return 0., 0


def flows(html):
    for row in re.split(r"</tr\s*>", html, flags=re.I):
        cells = [re.sub("<[^>]*>", "", c).strip() for c in
                 re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I | re.S)]
        if len(cells) < 3:
            continue
        try:
            day = datetime.strptime(cells[0], "%d %b %Y").date()
            value = float(cells[-1].replace(",", "").replace("(", "-").replace(")", ""))
        except ValueError:
            continue
        yield day, value


def history(name, today):
    def get(url, **params):
        response = requests.get(url, params=params, timeout=22,
                                headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        return response

    if name == "BTC_FLOW":
        return dict(flows(get("https://farside.co.uk/bitcoin-etf-flow-all-data/").text))
    if name in FRED:
        data = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + name, timeout=25)
        data.raise_for_status()
        return {date.fromisoformat(d): float(v) for d, v in
                list(csv.reader(data.text.splitlines()))[1:] if v not in ("", ".")}
    ticker = "USO" if name == "WTI_PROXY" else name
    url = "https://query1.finance.yahoo.com/v8/finance/chart/" + quote(ticker, safe="")
    data = get(url, range="1y", interval="1d").json()["chart"]["result"][0]
    close = (data["indicators"].get("adjclose") or [{}])[0].get("adjclose")
    close = close or data["indicators"]["quote"][0]["close"]
    return {datetime.fromtimestamp(t, timezone.utc).date(): v
            for t, v in zip(data["timestamp"], close) if v is not None}


def reading(name, series, today, slow):
    weekly = name == "WALCL"
    lag = (4 if weekly else 20) if slow else 5
    days = sorted(d for d, v in series.items() if d < today and math.isfinite(v))
    if len(days) < 61 + lag or (today - days[-1]).days > (12 if weekly else 5):
        return None
    days = days[-61-lag:]
    if (days[-1] - days[0]).days > (530 if weekly else 145):
        return None
    values = [series[d] for d in days]
    if name == "BTC_FLOW":
        moves = [sum(values[i-lag+1:i+1]) for i in range(lag, len(values))]
    elif name in FRED:
        moves = [b-a for a, b in zip(values, values[lag:])]
    else:
        if min(values) <= 0:
            return None
        moves = [b/a-1 for a, b in zip(values, values[lag:])]
    scale = mean(map(abs, moves[:-1]))
    strength = moves[-1] / scale if scale else 0
    return round(50 + 25 * max(-2, min(2, strength)), 2), days[-1].isoformat()


def monitor(now, fetch=history):
    today = now.astimezone(timezone.utc).date()
    items = [(group, token) for group, (_, names) in GROUPS.items() for token in names.split()]

    def sample(item):
        group, token = item
        name = token.lstrip("-")
        try:
            result = reading(name, fetch(name, today), today, group == "Policy")
            if result:
                score, day = result
                return dict(name=name, group=group, day=day,
                            score=round(100-score if token.startswith("-") else score, 2))
        except Exception as exc:
            return dict(name=name, group=group, score=None, reason=type(exc).__name__)
        return dict(name=name, group=group, score=None, reason="stale or insufficient")

    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(sample, items))
    groups = {}
    for group in GROUPS:
        values = [r["score"] for r in rows if r["group"] == group and r["score"] is not None]
        if len(values) >= 2:
            groups[group] = round(mean(values), 2)
    count = sum(r["score"] is not None for r in rows)
    score = None
    if count >= 21 and len(groups) == len(GROUPS):
        score = round(sum(GROUPS[g][0]*v for g, v in groups.items()) / 100, 2)
    fraction, cap = limits(score)
    fast = [g for g in GROUPS if g != "Policy"]
    appetite = (sum(GROUPS[g][0]*groups[g] for g in fast)/75
                if all(g in groups for g in fast) else None)

    def direction(value):
        return "unknown" if value is None else "up" if value > 50 else "down" if value < 50 else "flat"

    return dict(as_of=now.isoformat(), score=score, coverage=count, groups=groups,
                indicators=rows, policy=direction(groups.get("Policy")),
                appetite=direction(appetite), fraction=fraction, cap=cap)


def summary(m):
    value = "unavailable" if m["score"] is None else f"{m['score']}/100"
    warning = "⚠ Both falling. " if m["policy"] == m["appetite"] == "down" else ""
    return (f"{warning}Risk appetite {value} ({m['coverage']}/27) | Policy {m['policy']} | "
            f"Fast cycle {m['appetite']} | Paper risk {m['fraction']:.2%} | "
            f"Position cap {m['cap']}" if m["cap"] else
            f"{warning}Risk appetite {value} ({m['coverage']}/27) | New paper signals paused")
