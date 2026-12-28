import unittest
from datetime import date,timedelta
from systematic_challenger import *
def fixture(n=150):
 d=date(2024,1,1)
 return {k:[[(d+timedelta(days=i)).isoformat(),100+i,102+i,99+i,101+i] for i in range(n)] for k in ("A","B","C")}
class Test(unittest.TestCase):
 def test_no_future(self):
  a=fixture();p=weights(a,130,"ensemble")
  for rows in a.values():rows[130][4]*=10
  self.assertEqual(weights(a,130,"ensemble"),p)
 def test_caps(self):
  w=weights(fixture(),130,"ensemble")
  self.assertTrue(all(0<=x<=.2 for x in w.values()));self.assertLessEqual(sum(w.values()),.60000001)
 def test_gap(self):
  a=fixture();a["A"].pop(2)
  with self.assertRaises(ValueError):validate(a)
 def test_invalid_ohlc(self):
  a=fixture();a["A"][7][3]=10000
  with self.assertRaises(ValueError):validate(a)
 def test_higher_cost(self):
  a=fixture();s="2024-05-02";e="2024-05-25"
  self.assertGreater(run(a,s,e,"ensemble",.002)["end_equity"],run(a,s,e,"ensemble",.004)["end_equity"])
 def test_warmup(self):
  with self.assertRaises(ValueError):weights(fixture(),10,"ensemble")
 def test_downtrend_cash(self):
  a=fixture()
  for rows in a.values():
   for i,r in enumerate(rows):r[1:]=[300-i,301-i,298-i,299-i]
  self.assertEqual(sum(weights(a,130,"ensemble").values()),0)
if __name__=="__main__":unittest.main()
