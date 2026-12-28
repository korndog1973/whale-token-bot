import unittest
from datetime import datetime,timezone
from paper_execution_audit import audit
def sample():
 t={'asset':'A','signal_time':'2026-01-01','side':'LONG','status':'closed','net':-10.}
 es=[dict(asset='A',signal_time=t['signal_time'],kind='ENTRY',net=-1.,price=100.,quantity=1.,bar_end='2026-01-01'),
     dict(asset='A',signal_time=t['signal_time'],kind='STOP',net=-9.,price=92.,quantity=1.,bar_end='2026-01-02')]
 return {'trades':[t],'events':es,'metrics':{'realized_drawdown':.031}}
class Test(unittest.TestCase):
 def test_stress(self):
  a=audit(sample());self.assertEqual(a['matched_closed'],1);self.assertEqual(a['closed_net'],-10)
  self.assertAlmostEqual(a['extra_cost_stress'][1]['closed_net'],-10.192);self.assertTrue(a['guard_research_flags']['realized_drawdown_ge_3_percent'])
 def test_unmatched(self):
  s=sample();s['events'].pop();self.assertEqual(audit(s)['excluded'],1)
 def test_macro_context_only(self):
  m={"version":"roach-cross-asset-proxy-v1","mode":"paper_research_only","order_execution":False,"status":"fresh","as_of":"2026-12-28T00:00:00+00:00","latest":{"regime":"mixed"},"risk_off_40":36,"panic_watch":True,"btc_gate":"no_macro_veto"}
  now=datetime(2026,12,28,7,tzinfo=timezone.utc);a=audit(sample(),m,now);self.assertEqual(a["macro_context"]["regime"],"mixed");self.assertEqual(a["closed_net"],audit(sample())["closed_net"])
  self.assertEqual(audit(sample(),m,datetime(2026,12,30,tzinfo=timezone.utc))["macro_context"]["status"],"unavailable")
 def test_no_orders(self):
  self.assertFalse(audit(sample())['order_execution'])
if __name__=='__main__':unittest.main()
