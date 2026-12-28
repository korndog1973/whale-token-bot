import copy,unittest
from datetime import datetime,timedelta,timezone
from roach_cross_asset import evaluate,SYMBOLS
UTC=timezone.utc
END=datetime(2026,12,28,tzinfo=UTC)
def fake():
    start=END-timedelta(days=360)
    stock={s:[] for s in SYMBOLS};btc=[]
    for i in range(360):
        d=start+timedelta(days=i)
        ts=d.isoformat()
        if d.weekday()<5:
            for j,s in enumerate(SYMBOLS):
                stock[s].append([ts,100+i*(.027+j*.001)+((i%11)-5)*(.05+j*.003)])
        btc.append([ts,100+i*.3+(i%7)*.2])
    return {"stock":stock,"btc":btc,"source":"synthetic"}
class Study(unittest.TestCase):
    def test_fresh(self):
        r=evaluate(fake(),END.isoformat())
        self.assertEqual(r["status"],"fresh");self.assertFalse(r["order_execution"])
        self.assertEqual(len(r["latest"]["pillars"]),7);self.assertGreaterEqual(r["regime_sessions"],40)
    def test_future_no_effect(self):
        s=fake();a=evaluate(s,END.isoformat())
        for rows in [*s["stock"].values(),s["btc"]]:rows.append([END.isoformat(),999999])
        self.assertEqual(evaluate(s,END.isoformat()),a)
    def test_missing_btc(self):
        s=fake();s["btc"].pop()
        self.assertEqual(evaluate(s,END.isoformat())["btc_gate"],"stay_out")
    def test_missing_stock_session(self):
        s=fake();s["stock"]["HYG"].pop()
        self.assertEqual(evaluate(s,END.isoformat())["reason"],"unaligned equity sessions")
    def test_short_history(self):
        s=fake()
        for rows in s["stock"].values(): del rows[:-90]
        self.assertEqual(evaluate(s,END.isoformat())["status"],"unavailable")
    def test_duplicate(self):
        s=fake();s["stock"]["HYG"].append(s["stock"]["HYG"][-1])
        with self.assertRaises(ValueError): evaluate(s,END.isoformat())
    def test_nonfinite(self):
        s=fake();s["btc"][-1][1]=float("nan")
        with self.assertRaises(ValueError):evaluate(s,END.isoformat())
    def test_stale(self):
        self.assertEqual(evaluate(fake(),(END+timedelta(days=7)).isoformat())["status"],"unavailable")
    def test_history_causal(self):
        s=fake();early=END-timedelta(days=15)
        r=evaluate(s,early.isoformat());later=evaluate(s,END.isoformat())
        self.assertEqual(r["daily_history"],later["daily_history"][:len(r["daily_history"])])
if __name__=="__main__":unittest.main()
