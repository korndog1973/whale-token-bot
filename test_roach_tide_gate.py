import copy,json
from pathlib import Path
from roach_tide_gate import context,run,ASSETS
from test_paper_exit_study import simulate
feed=json.loads(Path(__file__).with_name("tide-fixture.json").read_text())
ASSET=next(iter(ASSETS)); AT=feed["as_of"]
def test_context():
    c=context(feed,ASSET,AT)
    assert c["state"]=="long_only" and set(c["closed_context"])=={"1D","4H","1H"}
    assert context(feed,"equity:NYSE:TEST:USD",AT)["state"]=="outside_scope"
    assert context(feed,ASSET,"2026-12-27T00:00:00+00:00")["state"]=="stay_out"
    assert context(feed,ASSET,"2026-12-29T00:00:00+00:00")["state"]=="stay_out"
    for mutation in ("venue","order_execution","rule_version"):
        f=copy.deepcopy(feed);f[mutation]="bad";assert context(f,ASSET,AT)["state"]=="stay_out"
    f=copy.deepcopy(feed);f["symbols"][0]["latest_closed"]["1H"]["end"]="2026-12-29T00:00:00+00:00";assert context(f,ASSET,AT)["state"]=="stay_out"
    f=copy.deepcopy(feed);f["symbols"][0].update(tide="falling",direction_filter="short_only");assert context(f,ASSET,AT)["state"]=="short_only"
    f=copy.deepcopy(feed);f["symbols"][0].update(tide="unclear",direction_filter="stay_out");assert context(f,ASSET,AT)["state"]=="stay_out"

def test_paired_gate_and_preserve_baseline():
    for side in ("LONG","SHORT"):
        w=simulate(side=side);t=w["trades"][0];t["asset"]=ASSET;t["signal_time"]=AT
        for e in w["events"]:e["asset"]=ASSET;e["signal_time"]=AT
        old=copy.deepcopy(w);snap={"generated_at": AT,"mode":"research_only","order_execution":False}
        s={};run(s,w,snap,feed,AT)
        assert w==old and len(s["signals"])==1
        c=next(iter(s["signals"].values()));assert c["allowed"]==(side=="LONG")
        assert s["report"]["counts"]["matched_closed"]==1
        assert abs(s["report"]["fixed_fill_net"]["baseline"]-t["net"])<1e-8
        assert abs(s["report"]["fixed_fill_net"]["tide"]-(t["net"] if side=="LONG" else 0))<1e-8
        oldc=copy.deepcopy(c);run(s,w,snap,{},AT);assert next(iter(s["signals"].values()))==oldc

def test_no_retroactive():
    s={};w={"trades":[{"asset":ASSET,"side":"LONG","signal_time":AT,"status":"pending"}],"events":[]}
    snap={"generated_at":AT,"mode":"research_only","order_execution":False}
    run(s,w,snap,feed,"2026-12-28T02:00:00+00:00")
    assert not s["signals"]
if __name__=="__main__":
    test_context();test_paired_gate_and_preserve_baseline();test_no_retroactive();print("Tide gate checks passed")
