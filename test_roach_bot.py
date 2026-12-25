from copy import deepcopy
from math import isclose
from paper_phase5 import new_ledger
from test_paper_exit_study import simulate, START
from roach_bot import start, remember, refresh, signal_context


def row(aligned=True):
    return {"technical":{"close":80 if aligned else 110,"sma200":100,"ema21":85,"ema55":90,"macd_histogram":-1}}


def test_reversal_and_follow_through():
    for side in ("LONG","SHORT"):
        for ending in ("stop","target"):
            l=simulate(side=side,second=ending)
            t=l["trades"][0]
            old=deepcopy(l)
            s=start(l,START)
            remember(s,t,row())
            report=refresh(s,l,START)
            assert report["matched_closed"]==1 and report["excluded"]==0
            a=report["arms"]
            assert isclose(a["whale_baseline"]["net"],t["net"])
            assert (a["take_half_at_tp1"]["net"]>t["net"])==(ending=="stop")
            assert isclose(a["half_equity_gap_exposure"]["net"],t["net"]*.5)
            assert isclose(a["strict_short_trend"]["net"],t["net"])
            assert all(l[k]==v for k,v in old.items())


def test_gap_and_missing_trend():
    l=simulate(side="SHORT",stop_first=True)
    t=l["trades"][0]
    s=start(l,START)
    remember(s,t,{})
    report=refresh(s,l,START)
    a=report["arms"]
    assert report["short_filter_unknown"]==1
    assert a["strict_short_trend"]["executed_closed"]==0
    assert a["strict_short_trend"]["net"]==0
    assert isclose(a["whale_baseline"]["net"],a["take_half_at_tp1"]["net"])
    assert signal_context(t,row(False))["short_trend_aligned"] is False


def test_no_lookahead_and_idempotence():
    l=simulate()
    s=start(l,"2026-12-25T00:00:00+00:00")
    a=refresh(s,l,s["started"])
    assert a["matched_closed"]==0 and a["verdict"].startswith("collecting")
    assert start(l,"2026-12-26T00:00:00+00:00") is s
    assert refresh(s,l,s["started"])==a


def test_corrupt_event_excluded():
    l=simulate()
    t=l["trades"][0]
    s=start(l,START)
    remember(s,t,row())
    l["events"][-1]["net"]+=1
    assert refresh(s,l,START)["excluded"]==1


def test_runner_records_new_signal_without_changing_baseline_rules():
    from paper_runner import run
    from datetime import datetime, timezone

    l=new_ledger()
    at='2026-12-25T03:34:18+00:00'
    asset='equity:NASDAQ:TSLA:USD'
    result = dict(asset=asset, provider='yahoo',
        timestamp=int(datetime.fromisoformat(at).timestamp()),
        directional=dict(direction='SHORT',short_score=85,long_score=30,
            plan=dict(entry_zone=[99,101],stop=110,targets=[90,80,70])),
        technical=row()['technical'])
    snapshot=dict(generated_at=at,results=[result],
        cross_asset=dict(score=61.64,as_of=at))
    assert run(l,snapshot,fetch=lambda *_: None)==[]
    assert l['cash']==10000 and len(l['trades'])==1
    assert l['trades'][0]['status']=='pending'
    assert l['trades'][0]['risk_fraction']==.005
    s=l['roach_bot']
    assert len(s['signals'])==1 and s['report']['active']==1
    run(l,snapshot,fetch=lambda *_: None)
    assert len(s['signals'])==1 and len(l['trades'])==1
