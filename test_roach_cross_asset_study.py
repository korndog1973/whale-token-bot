import unittest
from roach_cross_asset import VERSION
from roach_cross_asset_study import gate,run,ASSET
T="2026-12-28T07:25:00+00:00"
def rep(state="no_macro_veto"):
    return {"as_of":T,"version":VERSION,"mode":"paper_research_only","order_execution":False,"status":"fresh","last_btc_session":"2026-12-27","btc_gate":state}
def led():
    return {"trades":[{"asset":ASSET,"side":"LONG","signal_time":T,"status":"closed","net":-12}],"events":[{"asset":ASSET,"signal_time":T,"kind":"ENTRY","net":-2,"bar_end":T},{"asset":ASSET,"signal_time":T,"kind":"STOP","net":-10,"bar_end":T}]}
def snap():return {"mode":"research_only","order_execution":False,"generated_at":T}
class Gate(unittest.TestCase):
    def test_prospective_veto(self):
        s=run({},led(),snap(),rep("stay_out"),T)
        self.assertEqual(s["report"]["fixed_fill_net"],{"baseline":-12.,"macro_gate":0.})
    def test_no_veto(self):
        s=run({},led(),snap(),rep(),T)
        self.assertEqual(s["report"]["fixed_fill_net"],{"baseline":-12.,"macro_gate":-12.})
    def test_missing_or_future(self):
        self.assertEqual(gate({},T),"unavailable")
        self.assertEqual(gate(rep(),"2026-12-28T07:24:00+00:00"),"unavailable")
    def test_immutable_decision(self):
        s=run({},led(),snap(),rep("stay_out"),T)
        run(s,led(),snap(),rep(),T)
        self.assertEqual(s["report"]["fixed_fill_net"]["macro_gate"],0.)
    def test_no_backfill(self):
        s=run({},led(),snap(),rep(),"2026-12-28T08:00:00+00:00")
        self.assertFalse(s["signals"])
    def test_short_untouched(self):
        l=led();l["trades"][0]["side"]="SHORT"
        self.assertFalse(run({},l,snap(),rep(),T)["signals"])
if __name__=="__main__":unittest.main()
