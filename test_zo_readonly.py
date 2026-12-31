import unittest, copy
from zo_readonly import validate, FEEDS
class OracleTests(unittest.TestCase):
    def setUp(self):
        self.now=1798723365.5
        self.data={"success":True,"data":{"priceFeeds":[{"priceFeedId":i,"price":"12345","confidence":"10","exponent":-2,"priceUsd":123.45,"feedUpdateTimestamp":int(self.now*1e6)} for i in FEEDS]}}
    def test_ok(self):
        self.assertEqual(len(validate(self.data,self.now)["quotes"]),4)
        self.assertFalse(validate(self.data,self.now)["order_execution"])
    def test_stale(self):
        self.data["data"]["priceFeeds"][0]["feedUpdateTimestamp"]-=31_000_000
        with self.assertRaises(ValueError):validate(self.data,self.now)
    def test_missing(self):
        self.data["data"]["priceFeeds"].pop()
        with self.assertRaises(ValueError):validate(self.data,self.now)
    def test_duplicate(self):
        self.data["data"]["priceFeeds"][1]["priceFeedId"]=1
        with self.assertRaises(ValueError):validate(self.data,self.now)
    def test_bad_scale(self):
        self.data["data"]["priceFeeds"][0]["priceUsd"]=1230
        with self.assertRaises(ValueError):validate(self.data,self.now)
    def test_high_confidence(self):
        self.data["data"]["priceFeeds"][0]["confidence"]="500"
        with self.assertRaises(ValueError):validate(self.data,self.now)
    def test_future(self):
        self.data["data"]["priceFeeds"][0]["feedUpdateTimestamp"]+=3_000_000
        with self.assertRaises(ValueError):validate(self.data,self.now)
if __name__=="__main__": unittest.main()
