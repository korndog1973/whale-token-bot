"""Read a published Whale snapshot, write an isolated Roach research ledger."""
import argparse
import json
from datetime import datetime
from pathlib import Path

from roach_bot import start, remember, refresh
from paper_exit_study import stop_audit

def advance_roach(roach, whale, snapshot):
    if snapshot.get("mode") != "research_only" or snapshot.get("order_execution") is not False:
        raise ValueError("Expected paper-only snapshot")
    generated = snapshot["generated_at"]
    stamp = datetime.fromisoformat(generated)
    if stamp.tzinfo is None:
        raise ValueError("snapshot time must be timezone-aware")
    if roach.get("as_of") and stamp <= datetime.fromisoformat(roach["as_of"]):
        return False
    if not roach:
        roach.update(start({}, generated))
    rows = {r["asset"]: r for r in snapshot["results"]}
    # Record exact signal-time feature context only; never backfill old signals.
    for t in whale["trades"]:
        if t["signal_time"] == generated and t["asset"] in rows:
            remember(roach, t, rows[t["asset"]])
    refresh(roach, whale, generated)
    roach["stop_audit"] = stop_audit(whale)
    return True

def telegram_message(roach):
    report = roach["report"]
    lines = [
        "🪳 Roach Bot | PAPER RESEARCH ONLY",
        f"Scan (UTC): {roach['as_of']}",
        f"Matched closed: {report['matched_closed']}/50 | active: {report['active']}",
        f"Status: {report['verdict']}",
    ]
    if report["matched_closed"]:
        for label, name in (("🐋 Whale matched baseline","whale_baseline"),
                            ("50% at TP1","take_half_at_tp1"),
                            ("Half equity exposure","half_equity_gap_exposure"),
                            ("Strict short trend","strict_short_trend")):
            stats = report["arms"][name]
            r = stats['avg_R_per_executed_trade']
            lines.append(f"{label}: ${stats['net']:+.2f} | {stats['executed_closed']} closed" + (f" | {r:+.2f}R/trade" if r is not None else ""))
        lines.append("Paired fixed-quantity paper scenarios; not an independent account.")
    else:
        lines.append("No matched closes yet. No performance claim.")
    lines += ["Insider filter inactive pending SEC verification.", "No live orders. No automatic promotion."]
    return "\n".join(lines)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--whale',default='paper-ledger.json')
    parser.add_argument('--snapshot',default='scan-results.json')
    parser.add_argument('--roach',default='roach-ledger.json')
    parser.add_argument('--message',default='roach-message.txt')
    a=parser.parse_args()
    path=Path(a.roach)
    message=Path(a.message)
    message.unlink(missing_ok=True)
    roach=json.loads(path.read_text()) if path.exists() else {}
    if not advance_roach(roach,json.loads(Path(a.whale).read_text()),json.loads(Path(a.snapshot).read_text())):
        print("Roach snapshot unchanged; no message")
        return
    report=roach['report']
    # Notice first live research snapshot and changes to tracked activity/closed results.
    fingerprint=[len(roach['signals']),report['matched_closed'],report['active'],report['excluded']]
    if roach.get("notification_fingerprint") != fingerprint:
        message.write_text(telegram_message(roach),encoding="utf-8")
        # Save before attempting delivery to avoid repeated duplicates on retries.
        roach["notification_fingerprint"]=fingerprint
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(roach,indent=2,allow_nan=False))
    tmp.replace(path)

if __name__ == "__main__":
    main()
