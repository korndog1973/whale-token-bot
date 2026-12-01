from public_intelligence import annual_facts,cik
from opportunity_scanner import scan_universe
from global_market import Asset

def test_filing_cutoff():
    rows=[dict(val=1,end='2024-12-31',filed='2025-02-01',form='10-K'),dict(val=2,end='2024-12-31',filed='2025-03-01',form='10-K/A')]
    d={'facts':{'us-gaap':{'Assets':{'units':{'USD':rows}}}}}
    assert annual_facts(d,'2025-03-01')['assets']['val']==1
    assert cik(123)=='0000000123'
def test_scanner_failure(monkeypatch):
    def fail(*a): raise RuntimeError()
    monkeypatch.setattr('opportunity_scanner.fetch_asset',fail)
    a=Asset('AAPL','NASDAQ','equity','USD','aapl.us')
    assert scan_universe([(a,'stooq')])[0]['qualified'] is False
