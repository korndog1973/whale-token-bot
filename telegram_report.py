import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

def report(data):
    if data.get("mode") != "research_only" or data.get("order_execution") is not False:
        raise ValueError("Unexpected research mode")
    rows = data["results"]
    ranked = sorted((x for x in rows if isinstance(x.get("ranking_score"), (int,float)) and not x.get("error") and x.get("analysis_scope") != "quote_only"), key=lambda x: -x["ranking_score"])
    lines = ["🐋 Whale Token Bot | Phase 3", "Research only • No orders", "UTC: " + data["generated_at"], f"Daily coverage: {data['successful_assets']}/{len(rows)}", "", "Top research scores (not trade signals):"]
    for x in ranked[:5]:
        lines.append(f"{x['asset']} | {x['ranking_score']}/100 | {x.get('regime','unknown')}")
    lines.append(f"Qualified: {sum(x.get('qualified') is True for x in rows)}")
    warnings = [x["asset"] for x in rows if x.get("error") or not isinstance(x.get("ranking_score"), (int,float)) or x.get("analysis_scope") == "quote_only"]
    volatile = [x["asset"] for x in rows if (x.get("risk") or {}).get("elevated_volatility")]
    lines += ["Unscored / unavailable: " + (", ".join(warnings) or "none"), "Elevated volatility: " + (", ".join(volatile) or "none"), "Daily data; scores are not probabilities."]
    directional=[x for x in rows if x.get("directional")]
    if directional:
        lines[0]="🐋 Whale Token Bot | Phase 4"
        for side in ("LONG","SHORT"):
            key=side.lower()+"_score"
            lines.append(side+" research leaders:")
            for x in sorted(directional,key=lambda x:-x["directional"][key])[:3]:
                q=x["directional"]
                lines.append(f"{x['asset']} {q[key]}/100 | {q['direction']}")
                if q["direction"]==side and q["plan"]:
                    p=q["plan"]
                    lines.append(f"Zone {p['entry_zone']} Stop {p['stop']:.6g} Targets "+", ".join(f"{v:.6g}" for v in p["targets"])+" | reference R 1/2/3")
        lines.append("NO TRADE: "+str(sum(x["directional"]["direction"]=="NO TRADE" for x in directional)))
    return "\n".join(lines)

def send(message):
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
    chat = os.environ.get("TELEGRAM_CHAT_ID", "")
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token) or not re.fullmatch(r"-?[0-9]+", chat):
        raise SystemExit("Telegram credentials missing or malformed")
    try:
        request = urllib.request.Request("https://api.telegram.org/bot" + token + "/sendMessage", data=json.dumps({"chat_id":chat,"text":message[:4000]}).encode(), headers={"Content-Type":"application/json"}, method="POST")
        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.load(response)
        if result.get("ok") is not True:
            raise ValueError("Rejected")
    except Exception:
        raise SystemExit("Telegram delivery failed; check credentials and bot chat") from None
    print("Telegram API accepted message")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    parser.add_argument("--snapshot", default="scan-results.json")
    args = parser.parse_args()
    send("🐋 Whale Token Bot test: Telegram connection working. Research only; no orders." if args.test else report(json.loads(Path(args.snapshot).read_text())))
