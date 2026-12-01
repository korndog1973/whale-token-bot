from community_scan import snapshot
def test_snapshot_safety():
    d=snapshot(lambda universe:[{'asset':universe[0][0].key,'ranking_score':2,'qualified':True,'secret':'never publish'},{'asset':universe[1][0].key,'error':'Timeout','ranking_score':None}])
    assert d['order_execution'] is False
    assert d['successful_assets']==1
    assert all(r['qualified'] is False for r in d['results'])
    assert 'secret' not in d['results'][0]
    assert d['schema_version']==2
