"""Separate prospective BTC-long macro admission comparison for Roach paper research."""
import argparse,json,math
from collections import defaultdict
from datetime import datetime,timezone,timedelta
from pathlib import Path
from roach_cross_asset import stamp,VERSION
ASSET="crypto:Kraken:BTC:USD"
STUDY="roach-cross-asset-admission-v1"

def gate(report,signal_time):
    try:
        t=stamp(signal_time);obs=stamp(report["as_of"])
        if not timedelta(0)<=t-obs<=timedelta(hours=30):return "unavailable"
        if report["version"]!=VERSION or report["mode"]!="paper_research_only" or report["order_execution"] is not False or report["status"]!="fresh":return "unavailable"
        if datetime.fromisoformat(report["last_btc_session"]).date()!=t.date()-timedelta(days=1):return "unavailable"
        if report["btc_gate"] not in ("stay_out","no_macro_veto"):return "unavailable"
        return report["btc_gate"]
    except (ValueError,KeyError,TypeError):return "unavailable"

def run(study,ledger,snapshot,report,now):
    if snapshot["mode"]!="research_only" or snapshot["order_execution"] is not False:raise ValueError("paper only")
    if not study:study.update(version=STUDY,mode="paper_research_only",order_execution=False,started=now,signals={})
    if study["version"]!=STUDY or study["mode"]!="paper_research_only" or study["order_execution"] is not False:raise ValueError("invalid study")
    at=snapshot["generated_at"]; decision=stamp(at)
    if decision>stamp(now):raise ValueError("future snapshot")
    if decision>=stamp(study["started"]) and (not study.get("last_scan") or decision>stamp(study["last_scan"])):
        for trade in ledger["trades"]:
            if trade["asset"]!=ASSET or trade["side"]!="LONG" or stamp(trade["signal_time"])!=decision:continue
            state=gate(report,at);key=trade["asset"]+"|"+trade["signal_time"]
            study["signals"].setdefault(key,{"signal_time":at,"gate":state,"allowed":state=="no_macro_veto"})
        study["last_scan"]=at
    counts=defaultdict(int);net={"baseline":0.,"macro_gate":0.};flows={"baseline":defaultdict(float),"macro_gate":defaultdict(float)}
    events=defaultdict(list)
    for e in ledger["events"]:events[e["asset"]+"|"+e["signal_time"]].append(e)
    for trade in ledger["trades"]:
        key=trade["asset"]+"|"+trade["signal_time"]; row=study["signals"].get(key)
        if not row:continue
        counts["admitted" if row["allowed"] else "blocked"]+=1
        counts["state_"+row["gate"]]+=1
        if trade["status"]!="closed":continue
        es=events[key]
        if not es or es[0]["kind"]!="ENTRY" or not all(math.isfinite(e["net"]) for e in es) or not math.isclose(sum(e["net"] for e in es),trade["net"],abs_tol=1e-8):
            counts["excluded"]+=1;continue
        counts["matched_closed"]+=1
        for e in es:
            net["baseline"]+=e["net"];flows["baseline"][e["bar_end"]]+=e["net"]
            if row["allowed"]:net["macro_gate"]+=e["net"];flows["macro_gate"][e["bar_end"]]+=e["net"]
    def dd(flow):
        balance=peak=loss=0.
        for k in sorted(flow):balance+=flow[k];peak=max(peak,balance);loss=max(loss,peak-balance)
        return loss
    study.update(as_of=now,report={"counts":dict(counts),"fixed_fill_net":net,"realized_drawdown":{k:dd(v) for k,v in flows.items()},"note":"BTC-long admissions only; fixed matched fills/fees. No replacement positions, no automatic promotion, no live orders."})
    return study
def main():
    p=argparse.ArgumentParser()
    for k in ("whale","snapshot","macro","study"):p.add_argument("--"+k,required=True)
    a=p.parse_args();path=Path(a.study)
    load=lambda p:json.loads(Path(p).read_text())
    study=load(path) if path.exists() else {}
    try:macro=load(a.macro)
    except (OSError,ValueError):macro={}
    r=run(study,load(a.whale),load(a.snapshot),macro,datetime.now(timezone.utc).isoformat())
    tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(r,indent=2,allow_nan=False));tmp.replace(path)
    print(json.dumps(r["report"]))
if __name__=="__main__":main()
