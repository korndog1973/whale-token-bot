"""Roach Bot: forward-only, paired paper research. No order or alert execution."""
from math import isclose, isfinite
from collections import defaultdict
from paper_phase5 import FEE

MIN_CLOSED = 30
PREFERRED_CLOSED = 50
PRIMARY_ARM = 'take_half_at_tp1'
ARMS = ("whale_baseline", "take_half_at_tp1", "half_equity_gap_exposure", "strict_short_trend")


def start(ledger, generated):
    # Do not retroactively score unknown signal-time inputs.
    return ledger.setdefault("roach_bot", {
        "name": "Roach Bot", "mode": "paper_research_only",
        "started": generated, "signals": {},
        "insider_filter": "not active; verified timestamped Form 4 source feed required",
    })


def key(t):
    return t["asset"] + "|" + t["signal_time"]


def signal_context(trade, row):
    """Strict short requires three aligned confirmations at decision time.
    Missing or invalid inputs are unknown, not a confirmed downtrend.
    """
    tech = row.get("technical") or {}
    fields = ("close", "sma200", "ema21", "ema55", "macd_histogram")
    v = [tech.get(f) for f in fields]
    valid = all(isinstance(x, (int, float)) and not isinstance(x, bool) and isfinite(x) for x in v)
    aligned = valid and v[0] < v[1] and v[2] < v[3] and v[4] < 0
    return {
        "asset": trade["asset"], "side": trade["side"],
        "signal_time": trade["signal_time"],
        "short_trend_aligned": bool(aligned) if valid else None,
        "session_gap_exposure_scale": .5 if trade["asset"].split(":")[0] in ("equity", "etf") else 1.,
    }


def remember(study, trade, row):
    study["signals"].setdefault(key(trade), signal_context(trade, row))


def replay(trade, events):
    """Replay only matched, closed trades with the original entry and fills."""
    if not events or events[0]["kind"] != "ENTRY":
        return None
    size = events[0]["quantity"]
    if not isfinite(size) or size <= 0 or not isclose(sum(e["net"] for e in events), trade["net"], abs_tol=1e-8):
        return None
    remaining = size
    original_left = size
    result = []
    seen = set()
    for i, e in enumerate(events):
        k, q = e["kind"], e["quantity"]
        if not (isfinite(q) and q > 0 and isfinite(e["net"])):
            return None
        if i == 0:
            new_q = q
        elif k == "TP1" and k not in seen and isclose(q, size * .25):
            new_q = size * .50
        elif k == "TP2" and "TP1" in seen and k not in seen and isclose(q, size * .25):
            new_q = size * .25
        elif k == "SL" and i == len(events)-1 and isclose(q, original_left):
            new_q = remaining
        elif k == "TP3" and {"TP1","TP2"} <= seen and i == len(events)-1 and isclose(q, original_left):
            new_q = remaining
        else:
            return None
        if i:
            original_left -= q
            remaining -= new_q
        if original_left < -1e-8 or remaining < -1e-8:
            return None
        seen.add(k)
        result.append((e["bar_end"], e["net"], e["net"] * new_q/q))
    return result if isclose(original_left, 0., abs_tol=1e-8) and isclose(remaining, 0., abs_tol=1e-8) else None


def summarize(flows, per_trade):
    net = peak = dd = 0.
    for stamp in sorted(flows):
        net += flows[stamp]
        peak = max(peak, net)
        dd = max(dd, peak-net)
    n = len(per_trade)
    return dict(net=net, realized_drawdown_dollars=dd, executed_closed=n,
                avg_net_per_executed=net/n if n else None,
                wins=sum(x > 0 for x in per_trade),
                losses=sum(x < 0 for x in per_trade),
                win_rate=sum(x > 0 for x in per_trade)/n if n else None)


def refresh(study, ledger, generated):
    """Only accepted baseline trades with recorded signal-time context.
    No compounding, replacement trades, missed-signal fills, or market impact.
    """
    grouped = defaultdict(list)
    for e in ledger["events"]:
        grouped[key(e)].append(e)
    flows = {a: defaultdict(float) for a in ARMS}
    per_trade = {a: [] for a in ARMS}
    matched = excluded = active = skipped = unknown = 0
    risk_ratios = {a: [] for a in ARMS}
    paired = []
    for t in ledger["trades"]:
        context = study["signals"].get(key(t))
        if not context:
            continue
        if t["status"] in ("open", "pending"):
            active += 1
        if t["status"] != "closed":
            continue
        replayed = replay(t, grouped[key(t)])
        if replayed is None:
            excluded += 1
            continue
        size = grouped[key(t)][0]["quantity"]
        base_risk = size * (abs(t["entry"] - t["original_stop"]) + FEE * (t["entry"] + t["original_stop"]))
        if not isfinite(base_risk) or base_risk <= 0:
            excluded += 1
            continue
        matched += 1
        trend_ok = t["side"] != "SHORT" or context["short_trend_aligned"] is True
        if not trend_ok:
            skipped += 1
            unknown += context["short_trend_aligned"] is None
        totals = {a: 0. for a in ARMS}
        for stamp, old, new in replayed:
            values = (old, new, old*context["session_gap_exposure_scale"], old if trend_ok else 0.)
            for arm, value in zip(ARMS, values):
                flows[arm][stamp] += value
                totals[arm] += value
        for arm in ARMS:
            if arm != "strict_short_trend" or trend_ok:
                per_trade[arm].append(totals[arm])
                risk = base_risk * (context["session_gap_exposure_scale"] if arm == "half_equity_gap_exposure" else 1.)
                risk_ratios[arm].append(totals[arm] / risk)
        paired.append((t.get("exit_time", ""), key(t),
                       (totals[PRIMARY_ARM]-totals["whale_baseline"])/base_risk))
    paired.sort()
    def delta(points):
        return sum(x[2] for x in points)/len(points) if points else None
    arms = {a: summarize(flows[a], per_trade[a]) for a in ARMS}
    for a, stats in arms.items():
        stats["avg_R_per_executed_trade"] = sum(risk_ratios[a])/len(risk_ratios[a]) if risk_ratios[a] else None
        stats["avg_R_per_matched_signal"] = sum(risk_ratios[a])/matched if matched else None
    study["as_of"] = generated
    study["report"] = dict(matched_closed=matched, active=active, excluded=excluded,
        short_filter_skipped=skipped, short_filter_unknown=unknown,
        minimum_closed=MIN_CLOSED, preferred_closed=PREFERRED_CLOSED,
        verdict="collecting; no promotion" if matched < PREFERRED_CLOSED else "review only; no automatic promotion",
        primary_arm=PRIMARY_ARM, validation_n=min(matched, MIN_CLOSED),
        confirmation_n=max(0,matched-MIN_CLOSED),
        validation_avg_paired_delta_R=delta(paired[:MIN_CLOSED]),
        confirmation_avg_paired_delta_R=delta(paired[MIN_CLOSED:]),
        arms=arms)
    return study["report"]
