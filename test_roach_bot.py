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
            assert isclose(a["half_equity_gap_exposure"]["avg_R_per_executed_trade"],a["whale_baseline"]["avg_R_per_executed_trade"])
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
    assert a["strict_short_trend"]["avg_R_per_matched_signal"]==0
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


def test_runner_records_published_signal_without_modifying_whale():
    from roach_runner import advance_roach, telegram_message

    l=new_ledger()
    at='2026-12-25T03:34:18+00:00'
    t={"asset":"equity:NASDAQ:TSLA:USD","signal_time":at,"side":"SHORT","status":"pending"}
    l["trades"].append(t)
    snapshot=dict(mode="research_only",order_execution=False,generated_at=at,
        results=[dict(asset=t["asset"],technical=row()["technical"])])
    old=deepcopy(l)
    s={}
    assert advance_roach(s,l,snapshot)
    assert l==old and len(s["signals"])==1 and s["report"]["active"]==1
    assert "Roach Bot | PAPER RESEARCH ONLY" in telegram_message(s)
    assert not advance_roach(s,l,snapshot)
    assert l==old
    # A forced research exception cannot change the published baseline object.
    from unittest.mock import patch
    with patch("roach_runner.refresh",side_effect=RuntimeError("forced")):
        snapshot["generated_at"]="2026-12-26T03:34:18+00:00"
        try:
            advance_roach(s,l,snapshot)
        except RuntimeError:
            pass
        else:
            raise AssertionError("expected failure")
    assert l==old
