import argparse
import json
import os
import re
import urllib.request
from pathlib import Path

def readable_phase4(data, rows, directional):
    names={'AAPL':'Apple','SPY':'S&P 500 ETF','MSFT':'Microsoft','NVDA':'Nvidia','NG=F':'Natural gas futures','HG=F':'Copper futures','^GSPC':'S&P 500 index','7203.T':'Toyota','XAUUSD':'Spot gold','BTC':'Bitcoin','ETH':'Ethereum','SOL':'Solana'}
    def label(x):
        parts=x['asset'].split(':')
        symbol=parts[-2] if len(parts)>=4 else x['asset']
        return f"{names[symbol]} ({symbol})" if symbol in names else symbol
    def price(v):
        return f"{v:,.2f}" if abs(v)>=1 else f"{v:.6g}"
    lines=['🐋 Whale Token Bot | Phase 4','Research only • No orders','UTC: '+data['generated_at'],f"Daily coverage: {data['successful_assets']}/{len(rows)}"]
    for side,emoji in [('LONG','🟢'),('SHORT','🔴')]:
        key=side.lower()+'_score'
        candidates=sorted([x for x in directional if x['directional']['direction']==side and x['directional'].get('plan')],key=lambda x:-x['directional'][key])
        lines+=['',emoji+' '+side+' RESEARCH']
        if not candidates:
            lines.append('No eligible research setups')
        for x in candidates[:3]:
            q=x['directional']; p=q['plan']; score=q[key]
            currency=x['asset'].split(':')[-1] if ':' in x['asset'] else ''
            lines += ['',f"{label(x)} | {score}/100", 'Priority research' if score>=85 else 'Watch for confirmation',
                      f"Entry: {price(p['entry_zone'][0])} – {price(p['entry_zone'][1])} {currency}",
                      f"🛑 Stop: {price(p['stop'])}",
                      '🎯 Targets: '+ ' / '.join(price(v) for v in p['targets']),
                      'Reference reward/risk: 1R / 2R / 3R']
            if side=='SHORT': lines.append('Short access not verified')
        if len(candidates)>3: lines.append(f"+{len(candidates)-3} more in full snapshot")
    blocked=sorted([x for x in directional if x['directional']['direction']=='NO TRADE'],key=lambda x:-max(x['directional']['long_score'],x['directional']['short_score']))
    warnings=[label(x) for x in rows if x.get('error') or not x.get('directional')]
    volatile=[label(x) for x in rows if (x.get('risk') or {}).get('elevated_volatility')]
    lines+=['','📊 MARKET SUMMARY',f"NO TRADE: {len(blocked)}",f"Qualified: {sum(x.get('qualified') is True for x in rows)}"]
    for x in blocked[:3]:
        q=x['directional']
        lines.append(f"Watch: {label(x)} | L {q['long_score']} / S {q['short_score']} | NO TRADE")
    lines += ['Unavailable / unscored: '+(', '.join(warnings[:5]) or 'none')+(f" (+{len(warnings)-5} more)" if len(warnings)>5 else ''),
              f"Elevated volatility: {len(volatile)} assets", 'Daily + weekly analysis. Scores are not probabilities. Full details in research snapshot.']
    return '\n'.join(lines)

def report(data):
    message = research_report(data)
    if data.get('cross_asset'):
        from cross_asset import summary
        return summary(data['cross_asset']) + '\n' + message
    return message


def research_report(data):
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
        return readable_phase4(data, rows, directional)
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
