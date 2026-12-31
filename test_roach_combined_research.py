import unittest
from roach_combined_research import *
class TestJoint(unittest.TestCase):
 def setUp(self):
  self.now="2027-01-01T03:00:00+00:00";self.at="2027-01-01T01:00:00+00:00";self.key=ASSET+"|"+self.at
  self.t={"version":"roach-tide-gate-v1","mode":"paper_research_only","order_execution":False,"as_of":self.now,"signals":{self.key:{"signal_time":self.at,"state":"long_only","allowed":True,"side":"LONG"}}}
  self.m={"version":"roach-cross-asset-admission-v1","mode":"paper_research_only","order_execution":False,"as_of":self.now,"signals":{self.key:{"signal_time":self.at,"gate":"stay_out","allowed":False}}}
  self.l={"trades":[{"asset":ASSET,"side":"LONG","signal_time":self.at,"status":"closed","net":-2.}],"events":[{"asset":ASSET,"signal_time":self.at,"kind":"ENTRY","net":-2.,"bar_end":self.at}]}
 def test_gates(self):
  self.assertEqual(joint(self.t,self.m,self.l,self.now)["fixed_fill_net"],{"baseline":-2.,"tide":-2.,"macro":0.,"both":0.})
 def test_both(self):
  self.m["signals"][self.key].update(gate="no_macro_veto",allowed=True)
  self.assertEqual(joint(self.t,self.m,self.l,self.now)["fixed_fill_net"]["both"],-2.)
 def test_missing(self):
  self.t["signals"]={}
  self.assertEqual(joint(self.t,self.m,self.l,self.now)["counts"]["missing_matched_observation"],1)
 def test_unavailable(self):
  self.m["signals"][self.key]["gate"]="unavailable"
  self.assertEqual(joint(self.t,self.m,self.l,self.now)["counts"]["unavailable_observation"],1)
 def test_no_backfill(self):
  self.l["trades"][0]["signal_time"]="2026-12-30T01:00:00+00:00"
  self.assertEqual(joint(self.t,self.m,self.l,self.now)["counts"],{})
 def test_wallet_unavailable(self):
  self.assertIsNone(summarize({}, {}, {}, self.now)["external_wallet"]["native_sol"])
 def test_no_orders(self):
  self.t["order_execution"]=True
  with self.assertRaises(ValueError):joint(self.t,self.m,self.l,self.now)
if __name__=="__main__":unittest.main()
