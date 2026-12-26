import copy, unittest
from decimal import Decimal as D
from roach_tide_feed import Bar,DAY,HOUR,closed_bars,aggregate,direction,evaluate,SYMBOLS
def bar(i,h,l,c):
    c=D(str(c)); return Bar(i*DAY,(i+1)*DAY,c,D(str(h)),D(str(l)),c)
def rising():
    return [bar(i,*p) for i,p in enumerate([(11,8,9),(12,9,10),(11,7,9),(14,10,12),(13,9,11),(15,11,13)])]
def kline(t,interval,price="10"):
    return [t,price,price,price,price,"0",t+interval-1]
def fixture():
    cutoff=100*DAY+7*HOUR
    return {"as_of":"1970-04-11T07:00:00+00:00","venue":"Binance Spot","symbols":[{"symbol":s,"daily":[kline(t,DAY) for t in range(10*DAY,100*DAY,DAY)],"hourly":[kline(t,HOUR) for t in range(cutoff-48*HOUR,cutoff,HOUR)]} for s in SYMBOLS]}
class TideTests(unittest.TestCase):
    def test_rising(self):
        r=direction(rising()); self.assertEqual(r["tide"],"rising"); self.assertEqual(r["direction_filter"],"long_only"); self.assertEqual(r["last_two_swing_highs"][-1]["price"],"14")
    def test_falling(self):
        b=[Bar(x.start,x.end,30-x.o,30-x.l,30-x.h,30-x.c) for x in rising()]
        self.assertEqual(direction(b)["direction_filter"],"short_only")
    def test_insufficient_and_no_lookahead(self):
        self.assertEqual(direction(rising()[:-1])["tide"],"unclear")
    def test_mixed(self):
        b=rising(); b[4]=bar(4,13,6,11); self.assertEqual(direction(b)["direction_filter"],"stay_out")
    def test_wick_does_not_break(self):
        self.assertEqual(direction(rising()+[bar(6,16,8,12)])["tide"],"rising")
    def test_close_break_latches(self):
        b=rising()+[bar(6,16,8,8.5),bar(7,17,7,12)]
        r=direction(b); self.assertEqual(r["tide"],"unclear"); self.assertTrue(r["latch_invalidated"])
    def test_equality_conservative(self):
        self.assertEqual(direction(rising()+[bar(6,16,8,9)])["tide"],"unclear")
    def test_tied_swing_not_confirmed(self):
        b=rising(); b[4]=bar(4,14,9,11); self.assertEqual(direction(b)["tide"],"unclear")
    def test_future_ignored(self):
        rows=[kline(0,HOUR),kline(HOUR,HOUR),kline(2*HOUR,HOUR)]; b=closed_bars(rows,HOUR,2*HOUR,2); self.assertEqual(len(b),2); self.assertEqual(b[-1].end,2*HOUR)
    def test_gap_duplicate_invalid(self):
        for rows in ([kline(0,HOUR)],[kline(0,HOUR),kline(0,HOUR),kline(HOUR,HOUR)],[[0,"NaN","10","10","10",0,HOUR-1],kline(HOUR,HOUR)]):
            with self.assertRaises(ValueError): closed_bars(rows,HOUR,2*HOUR,2)
    def test_aggregate(self):
        b=closed_bars([kline(i*HOUR,HOUR,str(10+i)) for i in range(4)],HOUR,4*HOUR,4)
        c=aggregate(b,0,4); self.assertEqual((c.o,c.h,c.l,c.c),(D(10),D(13),D(10),D(13)))
    def test_all_fresh_and_no_orders(self):
        r=evaluate(fixture()); self.assertFalse(r["order_execution"]); self.assertTrue(all(s["status"]=="fresh" and s["candidate_signal"] is None for s in r["symbols"]))
    def test_mismatch_fails_closed(self):
        f=fixture(); f["symbols"][0]["daily"][-1][1:5]=["11"]*4
        r=evaluate(f); self.assertEqual(r["symbols"][0]["direction_filter"],"stay_out"); self.assertEqual(r["symbols"][0]["status"],"unavailable")
    def test_stale_fails_closed_independently(self):
        f=fixture(); f["symbols"][1]["hourly"].pop(); r=evaluate(f); self.assertEqual(r["symbols"][1]["status"],"unavailable"); self.assertEqual(r["symbols"][0]["status"],"fresh")
    def test_wrong_venue(self):
        f=fixture(); f["venue"]="Other"; self.assertRaises(ValueError,evaluate,f)
if __name__=="__main__": unittest.main()
