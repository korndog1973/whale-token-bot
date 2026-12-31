"""Read-only joint comparison of previously prospectively logged paper decisions.
No trade signals, orders, wallet signing or replacement positions. BTC LONG only
because the macro study is not validated for the other assets or sides.
"""
import argparse, json, math
from datetime import datetime,timezone,timedelta
from pathlib import Path
from collections import defaultdict
START="2026-12-31T13:56:47+00:00"
ASSET="crypto:Kraken:BTC:USD"
ARMS=("baseline","tide","macro","both")
def dt(s):
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("timezone required")
    return t.astimezone(timezone.utc)
def safe(s,version):
    return s.get("version")==version and s.get("mode")=="paper_research_only" and s.get("order_execution") is False
def joint(tide_study,macro_study,ledger,now):
    if not safe(tide_study,"roach-tide-gate-v1") or not safe(macro_study,"roach-cross-asset-admission-v1"):raise ValueError("unverified study")
    t=dt(now);start=dt(START)
    if any(dt(s["as_of"])>t for s in (tide_study,macro_study)):raise ValueError("future study")
    trows=tide_study["signals"];mrows=macro_study["signals"]
    counts=defaultdict(int);net={a:0. for a in ARMS};flows={a:defaultdict(float) for a in ARMS}
    groups=defaultdict(list)
    for e in ledger["events"]:groups[e["asset"]+"|"+e["signal_time"]].append(e)
    for x in ledger["trades"]:
        if x["asset"]!=ASSET or x["side"]!="LONG" or not start<=dt(x["signal_time"])<=t:continue
        key=ASSET+"|"+x["signal_time"]; tr=trows.get(key);mr=mrows.get(key)
        if not tr or not mr:
            counts["missing_matched_observation"]+=1;continue
        if tr["signal_time"]!=x["signal_time"] or mr["signal_time"]!=x["signal_time"] or tr["side"]!="LONG":
            counts["excluded"]+=1;continue
        if not isinstance(tr.get("allowed"),bool) or not isinstance(mr.get("allowed"),bool):
            counts["excluded"]+=1;continue
        if tr.get("reason")=="unavailable_or_stale" or mr.get("gate")=="unavailable":
            counts["unavailable_observation"]+=1;continue
        if tr["allowed"]!=(tr.get("state")=="long_only") or mr["allowed"]!=(mr.get("gate")=="no_macro_veto"):
            counts["excluded"]+=1;continue
        gates={"baseline":True,"tide":tr["allowed"],"macro":mr["allowed"],"both":tr["allowed"] and mr["allowed"]}
        counts["paired_observations"]+=1
        for a in ARMS:counts[a+"_admitted"]+=int(gates[a])
        if x["status"]!="closed":continue
        es=groups[key]
        if not es or es[0]["kind"]!="ENTRY" or not all(math.isfinite(e["net"]) and dt(e["bar_end"])<=t for e in es) or not math.isclose(sum(e["net"] for e in es),x["net"],abs_tol=1e-8):
            counts["excluded"]+=1;continue
        counts["matched_closed"]+=1
        for a in ARMS:
            if gates[a]:
                for e in es:net[a]+=e["net"];flows[a][e["bar_end"]]+=e["net"]
    def dd(f):
        total=peak=loss=0.
        for k in sorted(f):total+=f[k];peak=max(peak,total);loss=max(loss,peak-total)
        return loss
    return {"start":START,"scope":"prospectively paired BTC LONG paper admissions only","counts":dict(counts),"fixed_fill_net":net,"realized_drawdown":{a:dd(flows[a]) for a in ARMS},"note":"Only matched pre-existing decisions; unavailable comparisons excluded, no new orders or fill assumptions."}
def summarize(tide,macro,wallet,now):
    t=dt(now)
    def fresh(o,key,age):
        try:return timedelta(0)<=t-dt(o[key])<=age
        except (KeyError,TypeError,ValueError):return False
    tsafe=(tide.get("mode")=="paper_research_only" and tide.get("order_execution") is False and tide.get("rule_version")=="tide-v1-paper-direction" and fresh(tide,"as_of",timedelta(minutes=90)))
    msafe=(safe(macro,"roach-cross-asset-proxy-v1") and macro.get("status")=="fresh" and fresh(macro,"as_of",timedelta(hours=30)) and macro.get("last_btc_session")==str(t.date()-timedelta(days=1)))
    wsafe=(wallet.get("mode")=="wallet_observer_read_only" and wallet.get("order_execution") is False and wallet.get("status")=="verified" and fresh(wallet,"as_of",timedelta(hours=26)))
    dirs={s["symbol"]:s["tide"] if s.get("status")=="fresh" else "unavailable" for s in tide.get("symbols",[])} if tsafe else {}
    return {"tide":{"observed_at":tide.get("as_of"),"hour_close":tide.get("hour_close"),"directions":{s:dirs.get(s,"unavailable") for s in ("BTCUSDT","ETHUSDT","SOLUSDT")}},
            "macro":{"observed_at":macro.get("as_of"),"regime":macro.get("latest",{}).get("regime") if msafe else "unavailable","panic_watch":macro.get("panic_watch") if msafe else None,"btc_scope_only":True},
            "external_wallet":{"observed_at":wallet.get("as_of"),"native_sol":wallet.get("sol") if wsafe else None,"status":"verified_snapshot" if wsafe else "unavailable_or_stale","not_paper_equity":True}}
def main():
    p=argparse.ArgumentParser()
    for name in ("tide","macro","wallet","tide-study","macro-study","ledger","out"):p.add_argument("--"+name,required=True)
    a=p.parse_args(); load=lambda f:json.loads(Path(f).read_text())
    now=datetime.now(timezone.utc).isoformat()
    try:wallet=load(a.wallet)
    except (OSError,ValueError):wallet={}
    result={"mode":"paper_research_only","order_execution":False,"as_of":now,
            "context":summarize(load(a.tide),load(a.macro),wallet,now),
            "comparison":joint(load(a.tide_study),load(a.macro_study),load(a.ledger),now),
            "note":"No live execution, candidate signal or automatic strategy promotion."}
    p=Path(a.out);tmp=p.with_suffix(".tmp");tmp.write_text(json.dumps(result,indent=2,allow_nan=False));tmp.replace(p)
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
