import json,sqlite3
from tv_webhook import accept
def test_receiver(tmp_path):
    secret='a'*64; path='/tv/'+secret; db=str(tmp_path/'tv.db')
    data=dict(symbol='NASDAQ:AAPL',interval='60',event='bull_candidate',time=1000000,price=100)
    body=json.dumps(data)
    assert accept('/bad',body,secret,db,1000)==404
    assert accept(path,body,secret,db,2000)==400
    assert accept(path,body,secret,db,1000)==200
    assert accept(path,body,secret,db,1000)==200
    with sqlite3.connect(db) as c: assert c.execute('select count(*) from tv_alerts').fetchone()[0]==1
