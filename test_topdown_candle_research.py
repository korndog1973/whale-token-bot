import unittest
from datetime import datetime, timedelta, timezone
from topdown_candle_research import context

START=datetime(2026,12,12,tzinfo=timezone.utc)
H=timedelta(hours=1)
def rows():
    # First four 4H candles green, last two red; daily remains green.
    prices=[100]
    for i in range(48):
        prices.append(prices[-1]+(2 if i<16 or i>=24 else -1))
    return [{"timestamp":(START+i*H).isoformat(),"open":prices[i],
              "high":max(prices[i],prices[i+1])+1,"low":min(prices[i],prices[i+1])-1,
              "close":prices[i+1]} for i in range(48)]
def run(data, t=START+30*H, candidate="long"):
    return context(data,t,symbol="BTC/USDT",venue="synthetic",candidate=candidate)
class TestTopDown(unittest.TestCase):
    def test_day_one_color_and_day_two_counts(self):
        r=run(rows())
        self.assertEqual(r["latest_closed"]["1D"]["color"],"green")
        self.assertEqual(r["last_completed_utc_day"]["red_4h_count"],2)
        self.assertEqual(len(r["last_completed_utc_day"]["hourly"]),24)
        self.assertEqual(r["assessment"],"all_colors_aligned")
        self.assertFalse(r["order_execution"])
    def test_daily_precedes_lower_timeframes(self):
        self.assertEqual(run(rows(),candidate="short")["assessment"],"daily_conflict_or_neutral")
    def test_no_lookahead(self):
        data=rows(); t=START+30*H+timedelta(minutes=30)
        self.assertEqual(run(data,t),run(data[:30],t))
        self.assertEqual(run(data,t)["latest_closed"]["1H"]["end"],(START+30*H).isoformat())
    def test_missing_hour(self):
        self.assertEqual(run([x for i,x in enumerate(rows()) if i!=5])["assessment"],"unavailable")
        self.assertIsNone(run([x for i,x in enumerate(rows()) if i!=5])["last_completed_utc_day"]["red_4h_count"])
    def test_latest_gap_not_stale_fallback(self):
        self.assertIn("1H",run(rows()[:29])["missing"])
    def test_duplicate(self):
        data=rows()
        with self.assertRaises(ValueError): run(data+[data[0]])
    def test_wick_geometry(self):
        data=rows(); data[29].update(open=30,high=34,low=29,close=33)
        bar=run(data)["latest_closed"]["1H"]
        self.assertEqual((bar["upper_wick"],bar["lower_wick"],bar["body"],bar["range"]),("1","1","3","5"))
    def test_neutral(self):
        data=rows(); data[29]["close"]=data[29]["open"]
        self.assertEqual(run(data)["assessment"],"1h_conflict_or_neutral")
    def test_four_hour_conflict(self):
        self.assertEqual(run(rows(),START+24*H)["assessment"],"4h_conflict_or_neutral")
    def test_invalid_ohlc(self):
        data=rows(); data[0]["high"]=0
        with self.assertRaises(ValueError): run(data)
    def test_context_without_candidate(self):
        self.assertEqual(run(rows(),candidate=None)["assessment"],"context_only")
if __name__=="__main__": unittest.main()
