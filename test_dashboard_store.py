from dashboard_store import watchlist,read_table
from global_market import Asset
def test_watchlist(tmp_path):
    p=str(tmp_path/'dashboard.db')
    a=Asset('AAPL','NASDAQ','equity','USD','aapl.us')
    assert watchlist(p)==[]
    assert watchlist(p,add=(a,'stooq'))==[(a,'stooq')]
    assert watchlist(p,remove=('AAPL','NASDAQ','equity','USD'))==[]
def test_missing(tmp_path):
    assert read_table(str(tmp_path/'missing.db'),'events').empty
