"""Offline regression tests for public Binance whale snapshot."""
from binance_whales import analyze, snapshot

class Response:
    def __init__(self, value):
        self.value = value
    def raise_for_status(self):
        pass
    def json(self):
        return self.value

class FakeSession:
    def get(self, url, params, timeout):
        assert url.startswith("https://api.binance.com/api/v3/")
        assert params["symbol"] == "BTCUSDT"
        if url.endswith("/depth"):
            return Response({"bids": [["50000", "0.5"], ["49000", "0.01"]],
                             "asks": [["51000", "0.4"]]})
        return Response([
            {"p": "50000", "q": "0.3", "m": False, "T": 1733600000000},
            {"p": "50000", "q": "0.4", "m": True, "T": 1733600000001},
            {"p": "50000", "q": "0.01", "m": False, "T": 1733600000002},
        ])

def test_whale_flow():
    x = analyze("BTCUSDT", FakeSession())
    assert x["large_trade_count"] == 2
    assert x["large_buy_notional_usdt"] == 15000
    assert x["large_sell_notional_usdt"] == 20000
    assert x["large_trade_net_usdt"] == -5000
    assert x["largest_bid_walls"][0]["notional_usdt"] == 25000
    assert x["largest_ask_walls"][0]["notional_usdt"] == 20400

def test_paper_only():
    x = snapshot(("BTCUSDT",), FakeSession())
    assert x["order_execution"] is False
    assert x["research_only"] is True
    assert x["assets"][0]["symbol"] == "BTCUSDT"
