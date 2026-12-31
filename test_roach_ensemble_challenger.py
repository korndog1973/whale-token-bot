import unittest
from roach_ensemble_challenger import *
def candles(n=150):
    a=ms("2023-01-01")
    return [[a+i*DAY,100+i,102+i,99+i,101+i,10,a+(i+1)*DAY-1,0,0,7] for i in range(n)]
class TestEnsemble(unittest.TestCase):
 def test_valid(self):validate(candles())
 def test_future(self):
  with self.assertRaises(ValueError):validate(candles(),ms("2023-01-02"))
 def test_gap(self):
  r=candles();r.pop(90)
  with self.assertRaises(ValueError):validate(r)
 def test_no_lookahead(self):
  r=candles();v=vote(r,80,"fast");r[81][4]=0.;self.assertEqual(v,vote(r,80,"fast"))
 def test_cost(self):
  r=candles();x=evaluate(r,"2023-04-01","2023-05-01",.002);y=evaluate(r,"2023-04-01","2023-05-01",.004)
  self.assertGreater(x["hold"]["return_pct"],y["hold"]["return_pct"]);self.assertEqual(x["cash"]["return_pct"],0)
 def test_and(self):
  r=candles();z=evaluate(r,"2023-04-01","2023-05-01",.002);self.assertLessEqual(z["both"]["in_market_days"],min(z["fast"]["in_market_days"],z["slow"]["in_market_days"]))
if __name__=="__main__":unittest.main()
